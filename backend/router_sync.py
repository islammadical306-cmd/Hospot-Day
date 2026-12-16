import html
import logging
import re
import socket
import threading
import time
from datetime import datetime
from typing import Optional, Tuple
from urllib.parse import urlparse

import requests

from .database import connect

logger = logging.getLogger("hotspot_day.router_sync")

SUPPORTED_ADAPTERS = {"cudy_luci", "openwrt_ubus", "manual"}


class RouterSyncError(Exception):
    """Raised when syncing guest Wi-Fi credentials from a router fails."""


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _normalize_base_url(router_ip: str) -> str:
    raw = (router_ip or "").strip().rstrip("/")
    if not raw:
        raise RouterSyncError("Router IP is not configured.")
    if not raw.startswith(("http://", "https://")):
        raw = f"http://{raw}"
    parsed = urlparse(raw)
    if not parsed.netloc:
        raise RouterSyncError("Invalid Router IP or URL.")
    return f"{parsed.scheme}://{parsed.netloc}"


def _pick_guest_section(sections: dict, target_ssid: str) -> Optional[Tuple[str, str]]:
    """Find the guest wireless section from a UCI wireless config dictionary."""
    target_norm = (target_ssid or "").strip().lower()
    candidates = []
    for sec_name, sec in sections.items():
        if not isinstance(sec, dict):
            continue
        if sec.get(".type") not in (None, "wifi-iface"):
            continue
        ssid = str(sec.get("ssid", "")).strip()
        key = str(sec.get("key") or sec.get("sae_password") or "").strip()
        network = str(sec.get("network", "")).strip().lower()
        name_l = str(sec_name).lower()
        if not ssid:
            continue
        score = 0
        if target_norm and ssid.lower() == target_norm:
            score += 10
        if "guest" in name_l or "guest" in network:
            score += 5
        if score > 0:
            candidates.append((score, ssid, key))
    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0], reverse=True)
    _, ssid, key = candidates[0]
    return ssid, key


def _fetch_openwrt_ubus(
    base_url: str, username: str, password: str, target_ssid: str, timeout: float = 5.0
) -> Tuple[str, str]:
    ubus_url = f"{base_url}/ubus"
    try:
        login_resp = requests.post(
            ubus_url,
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "call",
                "params": [
                    "00000000000000000000000000000000",
                    "session",
                    "login",
                    {"username": username or "root", "password": password},
                ],
            },
            timeout=timeout,
            verify=False,
        )
        login_resp.raise_for_status()
        login_data = login_resp.json()
    except requests.RequestException as exc:
        raise RouterSyncError(f"Cannot reach OpenWrt ubus at {base_url}: {exc}") from exc
    except ValueError as exc:
        raise RouterSyncError("Invalid JSON response from OpenWrt ubus login.") from exc

    result = login_data.get("result")
    if not isinstance(result, list) or len(result) < 2 or result[0] != 0:
        raise RouterSyncError("OpenWrt ubus authentication failed. Check username/password.")
    session_id = result[1].get("ubus_rpc_session")
    if not session_id:
        raise RouterSyncError("OpenWrt ubus did not return a session token.")

    try:
        uci_resp = requests.post(
            ubus_url,
            json={
                "jsonrpc": "2.0",
                "id": 2,
                "method": "call",
                "params": [session_id, "uci", "get", {"config": "wireless"}],
            },
            timeout=timeout,
            verify=False,
        )
        uci_resp.raise_for_status()
        uci_data = uci_resp.json()
    except requests.RequestException as exc:
        raise RouterSyncError(f"Failed to read wireless config from OpenWrt ubus: {exc}") from exc
    except ValueError as exc:
        raise RouterSyncError("Invalid JSON response from OpenWrt uci.get.") from exc

    uci_result = uci_data.get("result")
    if not isinstance(uci_result, list) or len(uci_result) < 2 or uci_result[0] != 0:
        raise RouterSyncError("OpenWrt uci.get(wireless) returned an error or permission denied.")
    values = uci_result[1].get("values", {})
    found = _pick_guest_section(values, target_ssid)
    if not found:
        raise RouterSyncError(f"Guest SSID '{target_ssid}' not found in OpenWrt wireless config.")
    return found


def _extract_luci_inputs(page_html: str) -> dict:
    """Extract form input name->value pairs from LuCI HTML."""
    fields = {}
    for tag in re.findall(r"<input\b[^>]*>", page_html, flags=re.I):
        name_m = re.search(r'\bname=["\']([^"\']+)["\']', tag, flags=re.I)
        val_m = re.search(r'\bvalue=["\']([^"\']*)["\']', tag, flags=re.I)
        if name_m:
            fields[name_m.group(1)] = html.unescape(val_m.group(1)) if val_m else ""
    return fields


def _parse_luci_wireless_html(page_html: str, target_ssid: str) -> Optional[Tuple[str, str]]:
    fields = _extract_luci_inputs(page_html)
    grouped = {}
    for name, val in fields.items():
        m = re.match(r"cbid\.wireless\.([^.]+)\.(ssid|key|sae_password)$", name)
        if m:
            sec, key_name = m.group(1), m.group(2)
            grouped.setdefault(sec, {})[key_name] = val

    found = _pick_guest_section(grouped, target_ssid)
    if found:
        return found

    # Fallback for simplified guest network LuCI pages using direct field names
    direct_ssid = fields.get("ssid") or fields.get("guest_ssid")
    direct_key = fields.get("key") or fields.get("guest_password") or fields.get("password")
    if direct_ssid and direct_key is not None:
        if not target_ssid or direct_ssid.strip().lower() == target_ssid.strip().lower():
            return direct_ssid.strip(), direct_key.strip()
    return None


def _fetch_cudy_luci(
    base_url: str, username: str, password: str, target_ssid: str, timeout: float = 5.0
) -> Tuple[str, str]:
    sess = requests.Session()
    sess.verify = False
    login_url = f"{base_url}/cgi-bin/luci"
    try:
        resp = sess.post(
            login_url,
            data={"luci_username": username or "admin", "luci_password": password},
            timeout=timeout,
            allow_redirects=True,
        )
    except requests.RequestException as exc:
        raise RouterSyncError(f"Cannot connect to router at {base_url}: {exc}") from exc

    if resp.status_code in (401, 403):
        raise RouterSyncError("Router rejected login credentials (HTTP 401/403).")

    has_cookie = any("sysauth" in c.name.lower() for c in sess.cookies)
    stok_match = re.search(r"(;stok=[A-Za-z0-9]+)", resp.url) or re.search(
        r"(;stok=[A-Za-z0-9]+)", resp.text
    )
    stok = stok_match.group(1) if stok_match else ""
    if not has_cookie and not stok and "luci_password" in resp.text:
        raise RouterSyncError("Router LuCI login failed. Check router admin username/password.")

    luci_prefix = f"{base_url}/cgi-bin/luci{stok}"

    # 1) Try LuCI JSON-RPC uci if available
    try:
        rpc_resp = sess.post(
            f"{luci_prefix}/rpc/uci",
            json={"method": "get_all", "params": ["wireless"]},
            timeout=timeout,
        )
        if rpc_resp.status_code == 200:
            rpc_json = rpc_resp.json()
            if isinstance(rpc_json, dict) and isinstance(rpc_json.get("result"), dict):
                found = _pick_guest_section(rpc_json["result"], target_ssid)
                if found:
                    return found
    except Exception:
        pass

    # 2) Try standard Cudy/LuCI Guest Network & Wireless pages
    for path in ("/admin/network/guest", "/admin/network/wireless"):
        try:
            page = sess.get(f"{luci_prefix}{path}", timeout=timeout)
            if page.status_code == 200:
                found = _parse_luci_wireless_html(page.text, target_ssid)
                if found:
                    return found
        except requests.RequestException:
            continue

    raise RouterSyncError(
        "Logged into router, but could not find Guest Network password field on LuCI pages."
    )


def fetch_guest_credentials_from_router(
    adapter: str, router_ip: str, username: str, password: str, target_ssid: str
) -> Tuple[str, str]:
    base_url = _normalize_base_url(router_ip)
    if not password:
        raise RouterSyncError("Router admin password is not configured.")
    if adapter == "openwrt_ubus":
        return _fetch_openwrt_ubus(base_url, username, password, target_ssid)
    if adapter == "cudy_luci":
        return _fetch_cudy_luci(base_url, username, password, target_ssid)
    raise RouterSyncError(f"Unsupported router adapter for polling: {adapter}")


def apply_synced_credentials(
    ap_id: int, remote_ssid: str, remote_password: str, source: str = "router_sync"
) -> dict:
    """Persist updated guest SSID/password from the router into SQLite."""
    now = _now_iso()
    with connect() as c:
        row = c.execute(
            "SELECT id, guest_ssid, guest_password FROM access_points WHERE id=?", (ap_id,)
        ).fetchone()
        if not row:
            raise RouterSyncError("Access point not found.")

        new_ssid = remote_ssid.strip() if remote_ssid and remote_ssid.strip() else row["guest_ssid"]
        new_pass = remote_password if remote_password is not None else row["guest_password"]
        changed = (new_ssid != row["guest_ssid"]) or (new_pass != row["guest_password"])
        status = "synced_updated" if changed else "synced_no_change"

        c.execute(
            """UPDATE access_points
               SET guest_ssid=?, guest_password=?, last_synced_at=?,
                   last_sync_status=?, last_sync_error='', updated_at=?
               WHERE id=?""",
            (new_ssid, new_pass, now, status, now, ap_id),
        )
        if changed:
            c.execute(
                "INSERT INTO audit_logs(actor, action, details) VALUES(?,?,?)",
                (source, "guest_network.auto_updated", f"ap_id={ap_id};ssid={new_ssid}"),
            )

    return {
        "ok": True,
        "changed": changed,
        "ap_id": ap_id,
        "guest_ssid": new_ssid,
        "guest_password": new_pass,
        "status": status,
        "synced_at": now,
    }


def sync_access_point(ap_id: int) -> dict:
    """Poll the configured router for an AP and update local DB if its guest password changed."""
    with connect() as c:
        row = c.execute(
            """SELECT id, guest_ssid, guest_password, router_ip, router_adapter,
                      router_username, router_password
               FROM access_points WHERE id=?""",
            (ap_id,),
        ).fetchone()

    if not row:
        raise RouterSyncError("Access point not found.")

    adapter = (row["router_adapter"] or "cudy_luci").strip()
    now = _now_iso()

    if adapter == "manual":
        with connect() as c:
            c.execute(
                "UPDATE access_points SET last_synced_at=?, last_sync_status=?, last_sync_error='' WHERE id=?",
                (now, "manual_only", ap_id),
            )
        return {
            "ok": True,
            "changed": False,
            "ap_id": ap_id,
            "guest_ssid": row["guest_ssid"],
            "guest_password": row["guest_password"],
            "status": "manual_only",
            "synced_at": now,
        }

    if not row["router_ip"] or not row["router_password"]:
        msg = "Router IP and admin password must be saved before syncing."
        with connect() as c:
            c.execute(
                "UPDATE access_points SET last_sync_status=?, last_sync_error=? WHERE id=?",
                ("not_configured", msg, ap_id),
            )
        return {
            "ok": False,
            "changed": False,
            "ap_id": ap_id,
            "guest_ssid": row["guest_ssid"],
            "guest_password": row["guest_password"],
            "status": "not_configured",
            "error": msg,
            "synced_at": now,
        }

    try:
        remote_ssid, remote_pass = fetch_guest_credentials_from_router(
            adapter=adapter,
            router_ip=row["router_ip"],
            username=row["router_username"] or "admin",
            password=row["router_password"],
            target_ssid=row["guest_ssid"],
        )
        return apply_synced_credentials(ap_id, remote_ssid, remote_pass, source="router_sync")
    except RouterSyncError as exc:
        err_msg = str(exc)[:300]
        with connect() as c:
            c.execute(
                """UPDATE access_points
                   SET last_synced_at=?, last_sync_status='error', last_sync_error=?
                   WHERE id=?""",
                (now, err_msg, ap_id),
            )
        return {
            "ok": False,
            "changed": False,
            "ap_id": ap_id,
            "guest_ssid": row["guest_ssid"],
            "guest_password": row["guest_password"],
            "status": "error",
            "error": err_msg,
            "synced_at": now,
        }


class RouterSyncWorker:
    """Background daemon thread that periodically syncs APs with auto_sync_enabled=1."""

    def __init__(self, poll_tick_seconds: float = 5.0):
        self.poll_tick_seconds = poll_tick_seconds
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._last_attempt: dict[int, float] = {}

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="router-sync-worker", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                with connect() as c:
                    rows = c.execute(
                        """SELECT id, sync_interval_seconds
                           FROM access_points
                           WHERE auto_sync_enabled=1
                             AND router_adapter != 'manual'
                             AND router_ip != ''
                             AND router_password != ''"""
                    ).fetchall()
                now_mono = time.monotonic()
                for row in rows:
                    if self._stop.is_set():
                        break
                    ap_id = row["id"]
                    interval = max(10, int(row["sync_interval_seconds"] or 60))
                    if now_mono - self._last_attempt.get(ap_id, 0.0) >= interval:
                        self._last_attempt[ap_id] = now_mono
                        sync_access_point(ap_id)
            except Exception as exc:
                logger.warning("Router sync worker tick failed: %s", exc)
            self._stop.wait(self.poll_tick_seconds)


def probe_cudy_router(router_ip: str, timeout: float = 1.5) -> dict:
    """Check TCP reachability of common web admin ports on a Cudy router."""
    base_url = _normalize_base_url(router_ip)
    parsed = urlparse(base_url)
    host = parsed.hostname or ""
    ports_to_check = [parsed.port] if parsed.port else [80, 443, 8080, 8443]
    open_ports = []
    for port in ports_to_check:
        try:
            with socket.create_connection((host, port), timeout=timeout):
                open_ports.append(port)
        except OSError:
            pass
    return {"host": host, "base_url": base_url, "reachable": bool(open_ports), "open_ports": open_ports}


def _find_section_name(sections: dict, target_ssid: str, want_guest: bool = True) -> Optional[str]:
    target_norm = (target_ssid or "").strip().lower()
    best_name = None
    best_score = 0
    for sec_name, sec in sections.items():
        if not isinstance(sec, dict) or sec.get(".type") not in (None, "wifi-iface"):
            continue
        ssid = str(sec.get("ssid", "")).strip().lower()
        network = str(sec.get("network", "")).strip().lower()
        is_guest_sec = ("guest" in str(sec_name).lower()) or ("guest" in network)
        if want_guest != is_guest_sec and (not target_norm or ssid != target_norm):
            continue
        score = 1
        if target_norm and ssid == target_norm:
            score += 10
        if want_guest and is_guest_sec:
            score += 5
        if not want_guest and not is_guest_sec:
            score += 5
        if score > best_score:
            best_score = score
            best_name = sec_name
    return best_name


def push_cudy_guest_state(
    adapter: str,
    router_ip: str,
    username: str,
    password: str,
    guest_ssid: str,
    guest_password: str,
    enabled: bool,
    client_isolation: bool = True,
    timeout: float = 5.0,
) -> dict:
    """Push guest network enable/disable, SSID, key, and isolation to a Cudy/OpenWrt router."""
    if adapter == "manual":
        return {"pushed": False, "mode": "manual", "note": "Manual adapter selected; local state updated only."}
    if not router_ip or not password:
        return {"pushed": False, "mode": "unconfigured", "note": "Router IP/admin password not configured."}

    base_url = _normalize_base_url(router_ip)
    values = {
        "disabled": "0" if enabled else "1",
        "ssid": guest_ssid,
        "isolate": "1" if client_isolation else "0",
    }
    if guest_password:
        values["key"] = guest_password

    if adapter == "openwrt_ubus":
        ubus_url = f"{base_url}/ubus"
        try:
            login_resp = requests.post(
                ubus_url,
                json={
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "call",
                    "params": [
                        "00000000000000000000000000000000",
                        "session",
                        "login",
                        {"username": username or "root", "password": password},
                    ],
                },
                timeout=timeout,
                verify=False,
            ).json()
            res = login_resp.get("result") or []
            if len(res) < 2 or res[0] != 0:
                raise RouterSyncError("OpenWrt ubus authentication failed.")
            sid = res[1]["ubus_rpc_session"]
            uci_get = requests.post(
                ubus_url,
                json={"jsonrpc": "2.0", "id": 2, "method": "call", "params": [sid, "uci", "get", {"config": "wireless"}]},
                timeout=timeout,
                verify=False,
            ).json()
            sections = ((uci_get.get("result") or [None, {}])[1] or {}).get("values", {})
            sec_name = _find_section_name(sections, guest_ssid, want_guest=True)
            if not sec_name:
                raise RouterSyncError(f"Guest wireless section '{guest_ssid}' not found in router UCI.")
            set_resp = requests.post(
                ubus_url,
                json={
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "call",
                    "params": [sid, "uci", "set", {"config": "wireless", "section": sec_name, "values": values}],
                },
                timeout=timeout,
                verify=False,
            ).json()
            if (set_resp.get("result") or [1])[0] != 0:
                raise RouterSyncError("OpenWrt uci.set rejected guest network update.")
            requests.post(
                ubus_url,
                json={"jsonrpc": "2.0", "id": 4, "method": "call", "params": [sid, "uci", "commit", {"config": "wireless"}]},
                timeout=timeout,
                verify=False,
            )
            requests.post(
                ubus_url,
                json={"jsonrpc": "2.0", "id": 5, "method": "call", "params": [sid, "network", "reload", {}]},
                timeout=timeout,
                verify=False,
            )
            return {"pushed": True, "mode": "openwrt_ubus", "section": sec_name}
        except requests.RequestException as exc:
            raise RouterSyncError(f"Cannot reach OpenWrt ubus router: {exc}") from exc

    if adapter == "cudy_luci":
        sess = requests.Session()
        sess.verify = False
        try:
            resp = sess.post(
                f"{base_url}/cgi-bin/luci",
                data={"luci_username": username or "admin", "luci_password": password},
                timeout=timeout,
                allow_redirects=True,
            )
        except requests.RequestException as exc:
            raise RouterSyncError(f"Cannot reach Cudy router at {base_url}: {exc}") from exc
        if resp.status_code in (401, 403):
            raise RouterSyncError("Cudy router rejected admin credentials.")
        stok_match = re.search(r"(;stok=[A-Za-z0-9]+)", resp.url) or re.search(r"(;stok=[A-Za-z0-9]+)", resp.text)
        stok = stok_match.group(1) if stok_match else ""
        luci_prefix = f"{base_url}/cgi-bin/luci{stok}"
        try:
            all_res = sess.post(
                f"{luci_prefix}/rpc/uci",
                json={"method": "get_all", "params": ["wireless"]},
                timeout=timeout,
            )
            if all_res.status_code == 200 and isinstance(all_res.json().get("result"), dict):
                sec_name = _find_section_name(all_res.json()["result"], guest_ssid, want_guest=True)
                if sec_name:
                    for k, v in values.items():
                        sess.post(
                            f"{luci_prefix}/rpc/uci",
                            json={"method": "set", "params": ["wireless", sec_name, k, v]},
                            timeout=timeout,
                        )
                    sess.post(
                        f"{luci_prefix}/rpc/uci",
                        json={"method": "commit", "params": ["wireless"]},
                        timeout=timeout,
                    )
                    return {"pushed": True, "mode": "cudy_luci_rpc", "section": sec_name}
        except Exception:
            pass
        return {
            "pushed": False,
            "mode": "cudy_luci_readonly",
            "note": "Cudy LuCI web session reached, but /rpc/uci write endpoint is unavailable on this firmware; apply toggle in Cudy Admin UI if needed.",
        }

    raise RouterSyncError(f"Unsupported adapter: {adapter}")


def provision_cudy_router(ap_id: int, demo_mode: bool = False) -> dict:
    """Verify Cudy WR1200 reachability/credentials (or activate local demo mode) and mark AP provisioned."""
    with connect() as c:
        row = c.execute("SELECT * FROM access_points WHERE id=?", (ap_id,)).fetchone()
        if not row:
            raise RouterSyncError("Access point not found.")

    now = _now_iso()
    if demo_mode:
        with connect() as c:
            c.execute(
                """UPDATE access_points
                   SET status='provisioned', tunnel_exit_mode='demo_local_mode',
                       last_sync_status='demo_provisioned', last_sync_error='', updated_at=?
                   WHERE id=?""",
                (now, ap_id),
            )
            c.execute(
                "INSERT INTO audit_logs(actor, action, details) VALUES(?,?,?)",
                ("admin", "cudy.provisioned_demo", f"ap_id={ap_id}"),
            )
        return {
            "ok": True,
            "mode": "demo_local_mode",
            "status": "provisioned",
            "message": "লোকাল পিসি ডেমো মোডে Cudy AP সক্রিয় করা হয়েছে (বাস্তব রাউটার সংযুক্ত নয়)।",
        }

    if not row["router_ip"]:
        raise RouterSyncError("Cudy রাউটারের IP (যেমন 192.168.10.1) লিখুন অথবা Demo Mode ব্যবহার করুন।")

    probe = probe_cudy_router(row["router_ip"])
    if not probe["reachable"]:
        raise RouterSyncError(f"রাউটার {probe['host']} পোর্টে (80/443/8080/8443) সাড়া দিচ্ছে না।")

    if row["router_adapter"] != "manual" and row["router_password"]:
        remote_ssid, remote_pass = fetch_guest_credentials_from_router(
            adapter=row["router_adapter"],
            router_ip=row["router_ip"],
            username=row["router_username"] or "admin",
            password=row["router_password"],
            target_ssid=row["guest_ssid"],
        )
        apply_synced_credentials(ap_id, remote_ssid, remote_pass, source="cudy_provision")

    with connect() as c:
        c.execute(
            """UPDATE access_points
               SET status='provisioned', tunnel_exit_mode='cudy_direct', updated_at=?
               WHERE id=?""",
            (now, ap_id),
        )
        c.execute(
            "INSERT INTO audit_logs(actor, action, details) VALUES(?,?,?)",
            ("admin", "cudy.provisioned_live", f"ap_id={ap_id};ip={row['router_ip']};ports={probe['open_ports']}"),
        )
    return {
        "ok": True,
        "mode": "cudy_live",
        "status": "provisioned",
        "probe": probe,
        "message": f"Cudy রাউটার ({probe['host']}) যাচাই ও Provision সম্পন্ন হয়েছে।",
    }

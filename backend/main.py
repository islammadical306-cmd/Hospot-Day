
import base64
import io
import os
import secrets
import string
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from typing import Optional
from uuid import uuid4

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from .database import connect, init_db
from .router_sync import (
    SUPPORTED_ADAPTERS,
    RouterSyncError,
    RouterSyncWorker,
    apply_synced_credentials,
    probe_cudy_router,
    provision_cudy_router,
    push_cudy_guest_state,
    sync_access_point,
)
from .web_dashboard import DASHBOARD_HTML, PORTAL_HTML

sync_worker = RouterSyncWorker()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    sync_worker.start()
    try:
        yield
    finally:
        sync_worker.stop()


app = FastAPI(
    title="স্বাধীন হটস্পট API (Shadhin Hotspot)",
    version="0.2.0",
    description="স্বাধীন হটস্পট — Cudy WR1200 ও Windows-first কমিউনিটি ওয়াইফাই শেয়ারিং প্ল্যাটফর্ম",
    lifespan=lifespan,
)


def _is_dev_mode() -> bool:
    return os.getenv("APP_ENV", "development").strip().lower() in {"development", "dev", "test"}


def _make_qr_base64(payload: str) -> Optional[str]:
    try:
        import qrcode

        img = qrcode.make(payload)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception:
        return None


def _sanitize_ap_row(row) -> dict:
    d = dict(row)
    d["has_router_password"] = bool(d.pop("router_password", ""))
    return d


class HostIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    phone: str = Field(min_length=8, max_length=20)
    location: str = ""


class APIn(BaseModel):
    host_id: int
    name: str
    router_vendor: str = ""
    router_model: str = ""
    guest_ssid: str = "GEST"
    guest_password: str = ""
    router_ip: str = ""
    router_adapter: str = "cudy_luci"
    router_username: str = "admin"
    router_password: str = ""
    auto_sync_enabled: bool = False
    sync_interval_seconds: int = Field(default=60, ge=10, le=3600)
    max_guests: int = Field(default=8, ge=1, le=250)
    guest_speed_mbps: float = Field(default=5, gt=0, le=1000)


class GuestNetworkUpdateIn(BaseModel):
    guest_ssid: str = Field(min_length=1, max_length=64)
    guest_password: str = Field(default="", max_length=128)
    router_ip: str = ""
    router_adapter: str = "cudy_luci"
    router_username: str = "admin"
    router_password: Optional[str] = None
    clear_router_password: bool = False
    auto_sync_enabled: bool = False
    sync_interval_seconds: int = Field(default=60, ge=10, le=3600)


class RouterWebhookSyncIn(BaseModel):
    guest_ssid: Optional[str] = Field(default=None, max_length=64)
    guest_password: str = Field(min_length=1, max_length=128)


class SharingIn(BaseModel):
    enabled: bool


class OtpSendIn(BaseModel):
    phone: str = Field(min_length=8, max_length=20)
    role: str = "guest"


class OtpVerifyIn(BaseModel):
    phone: str = Field(min_length=8, max_length=20)
    code: str = Field(min_length=4, max_length=10)


class TrialActivateIn(BaseModel):
    guest_phone: str = Field(min_length=8, max_length=20)
    access_point_id: int


class DemoVerifyPaymentIn(BaseModel):
    access_point_id: int


class CudyProvisionIn(BaseModel):
    demo_mode: bool = False


class HostControlsIn(BaseModel):
    sharing_enabled: Optional[bool] = None
    schedule_enabled: bool = False
    schedule_start: str = "09:00"
    schedule_end: str = "22:00"
    max_guests: int = Field(default=8, ge=1, le=250)
    guest_speed_mbps: float = Field(default=5, gt=0, le=1000)
    host_priority: bool = True
    client_isolation: bool = True
    lan_isolation: bool = True
    new_device_alert: bool = True
    require_device_approval: bool = False


class PrivateWifiRotateIn(BaseModel):
    private_ssid: Optional[str] = None
    custom_password: Optional[str] = None


class GuestBlockIn(BaseModel):
    blocked: bool


class DeviceActionIn(BaseModel):
    action: str  # approved | blocked


class SimulateDeviceIn(BaseModel):
    access_point_id: int
    device_name: str = "Unknown Android Phone"
    mac_address: Optional[str] = None
    ip_address: Optional[str] = None


class PayoutRequestIn(BaseModel):
    host_id: int
    provider: str
    account_phone: str = Field(min_length=8, max_length=20)
    amount_paisa: Optional[int] = None


class PaymentIntentIn(BaseModel):
    guest_phone: str
    host_id: int
    plan_id: int
    provider: str
    idempotency_key: Optional[str] = None


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def web_dashboard():
    return DASHBOARD_HTML


@app.get("/portal", response_class=HTMLResponse, include_in_schema=False)
def guest_portal():
    return PORTAL_HTML


@app.get("/health")
def health():
    return {"ok": True, "service": "shadhin-hotspot-api", "version": "0.2.0"}


@app.get("/dashboard")
def dashboard():
    with connect() as c:
        hosts = c.execute("SELECT COUNT(*) n FROM hosts").fetchone()["n"]
        aps = c.execute("SELECT COUNT(*) n FROM access_points").fetchone()["n"]
        enabled = c.execute("SELECT COUNT(*) n FROM access_points WHERE sharing_enabled=1").fetchone()["n"]
        paid = c.execute("SELECT COALESCE(SUM(amount_paisa),0) n FROM payments WHERE status='paid'").fetchone()["n"]
        sessions = c.execute("SELECT COUNT(*) n FROM sessions WHERE status='active'").fetchone()["n"]
    return {
        "hosts": hosts,
        "access_points": aps,
        "sharing_enabled": enabled,
        "paid_sales_paisa": paid,
        "active_sessions": sessions,
    }


@app.get("/plans")
def plans():
    with connect() as c:
        rows = c.execute("SELECT * FROM plans WHERE active=1 ORDER BY price_paisa").fetchall()
    return [dict(r) for r in rows]


@app.post("/hosts")
def create_host(data: HostIn):
    try:
        with connect() as c:
            cur = c.execute(
                "INSERT INTO hosts(name,phone,location) VALUES(?,?,?)",
                (data.name, data.phone, data.location),
            )
            host_id = cur.lastrowid
            c.execute(
                "INSERT INTO audit_logs(actor,action,details) VALUES(?,?,?)",
                ("system", "host.created", f"host_id={host_id}"),
            )
        return {"id": host_id, "status": "pending"}
    except Exception:
        raise HTTPException(409, "Host could not be created; phone may already exist.")


@app.get("/hosts")
def hosts():
    with connect() as c:
        rows = c.execute(
            "SELECT id,name,phone,location,status,commission_rate FROM hosts ORDER BY id DESC"
        ).fetchall()
    return [dict(r) for r in rows]


@app.post("/access-points")
def create_ap(data: APIn):
    if data.router_adapter not in SUPPORTED_ADAPTERS:
        raise HTTPException(400, f"Unsupported router adapter. Choose from: {sorted(SUPPORTED_ADAPTERS)}")
    with connect() as c:
        if not c.execute("SELECT id FROM hosts WHERE id=?", (data.host_id,)).fetchone():
            raise HTTPException(404, "Host not found")
        cur = c.execute(
            """INSERT INTO access_points
               (host_id,name,router_vendor,router_model,guest_ssid,guest_password,
                router_ip,router_adapter,router_username,router_password,
                auto_sync_enabled,sync_interval_seconds,max_guests,guest_speed_mbps)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                data.host_id,
                data.name,
                data.router_vendor,
                data.router_model,
                data.guest_ssid,
                data.guest_password,
                data.router_ip.strip(),
                data.router_adapter,
                data.router_username.strip() or "admin",
                data.router_password,
                int(data.auto_sync_enabled),
                data.sync_interval_seconds,
                data.max_guests,
                data.guest_speed_mbps,
            ),
        )
        return {"id": cur.lastrowid, "status": "unprovisioned"}


@app.get("/access-points")
def access_points():
    with connect() as c:
        rows = c.execute(
            """SELECT a.*,h.name host_name FROM access_points a
               JOIN hosts h ON h.id=a.host_id ORDER BY a.id ASC"""
        ).fetchall()
    return [_sanitize_ap_row(r) for r in rows]


@app.put("/access-points/{ap_id}/guest-network")
def update_guest_network(ap_id: int, data: GuestNetworkUpdateIn):
    if data.router_adapter not in SUPPORTED_ADAPTERS:
        raise HTTPException(400, f"Unsupported router adapter. Choose from: {sorted(SUPPORTED_ADAPTERS)}")
    now = datetime.now().isoformat(timespec="seconds")
    with connect() as c:
        row = c.execute("SELECT * FROM access_points WHERE id=?", (ap_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Access point not found")

        new_router_password = row["router_password"]
        if data.clear_router_password:
            new_router_password = ""
        elif data.router_password:
            new_router_password = data.router_password

        ssid_clean = data.guest_ssid.strip()
        c.execute(
            """UPDATE access_points
               SET guest_ssid=?, guest_password=?, router_ip=?, router_adapter=?,
                   router_username=?, router_password=?, auto_sync_enabled=?,
                   sync_interval_seconds=?, updated_at=?
               WHERE id=?""",
            (
                ssid_clean,
                data.guest_password,
                data.router_ip.strip(),
                data.router_adapter,
                data.router_username.strip() or "admin",
                new_router_password,
                int(data.auto_sync_enabled),
                data.sync_interval_seconds,
                now,
                ap_id,
            ),
        )
        changed_creds = (ssid_clean != row["guest_ssid"]) or (data.guest_password != row["guest_password"])
        action = "guest_network.updated" if changed_creds else "router_sync.config_updated"
        c.execute(
            "INSERT INTO audit_logs(actor,action,details) VALUES(?,?,?)",
            ("admin", action, f"ap_id={ap_id};ssid={ssid_clean};auto_sync={data.auto_sync_enabled}"),
        )
        updated = c.execute(
            """SELECT a.*,h.name host_name FROM access_points a
               JOIN hosts h ON h.id=a.host_id WHERE a.id=?""",
            (ap_id,),
        ).fetchone()
    return _sanitize_ap_row(updated)


@app.post("/access-points/{ap_id}/sync")
def trigger_router_sync(ap_id: int):
    try:
        return sync_access_point(ap_id)
    except RouterSyncError as exc:
        if "not found" in str(exc).lower():
            raise HTTPException(404, str(exc))
        raise HTTPException(400, str(exc))


@app.post("/access-points/{ap_id}/sync-webhook")
def router_sync_webhook(
    ap_id: int,
    data: RouterWebhookSyncIn,
    request: Request,
    x_sync_token: Optional[str] = Header(default=None),
):
    expected_token = os.getenv("ROUTER_SYNC_WEBHOOK_TOKEN", "").strip()
    if expected_token:
        if x_sync_token != expected_token:
            raise HTTPException(403, "Invalid X-Sync-Token")
    else:
        client_host = request.client.host if request.client else ""
        if client_host not in ("127.0.0.1", "::1", "testclient"):
            raise HTTPException(403, "ROUTER_SYNC_WEBHOOK_TOKEN is required for non-local webhook calls")

    try:
        return apply_synced_credentials(
            ap_id=ap_id,
            remote_ssid=data.guest_ssid or "",
            remote_password=data.guest_password,
            source="router_webhook",
        )
    except RouterSyncError as exc:
        raise HTTPException(404, str(exc))


@app.post("/access-points/{ap_id}/sharing")
def set_sharing(ap_id: int, data: SharingIn):
    # Important: updates the platform database only. Router agent integration is a separate stage.
    with connect() as c:
        row = c.execute("SELECT id,status FROM access_points WHERE id=?", (ap_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Access point not found")
        if data.enabled and row["status"] != "provisioned":
            raise HTTPException(409, "Router is not provisioned. Sharing cannot be enabled on real hardware.")
        c.execute("UPDATE access_points SET sharing_enabled=? WHERE id=?", (int(data.enabled), ap_id))
        c.execute(
            "INSERT INTO audit_logs(actor,action,details) VALUES(?,?,?)",
            ("admin", "sharing.changed", f"ap_id={ap_id};enabled={data.enabled}"),
        )
    return {"id": ap_id, "sharing_enabled": data.enabled}


@app.post("/payments/intents")
def payment_intent(data: PaymentIntentIn):
    # No fake payment success. A real provider adapter + signed webhook must be integrated.
    if data.provider.lower() not in {"bkash", "nagad", "rocket", "card"}:
        raise HTTPException(400, "Unsupported payment provider")
    with connect() as c:
        plan = c.execute("SELECT * FROM plans WHERE id=? AND active=1", (data.plan_id,)).fetchone()
        host = c.execute("SELECT id FROM hosts WHERE id=?", (data.host_id,)).fetchone()
        if not plan or not host:
            raise HTTPException(404, "Host or plan not found")
        guest = c.execute("SELECT id FROM guests WHERE phone=?", (data.guest_phone,)).fetchone()
        if not guest:
            guest_id = c.execute("INSERT INTO guests(phone) VALUES(?)", (data.guest_phone,)).lastrowid
        else:
            guest_id = guest["id"]
        key = data.idempotency_key or str(uuid4())
        try:
            cur = c.execute(
                """INSERT INTO payments
                   (guest_id,host_id,plan_id,provider,amount_paisa,idempotency_key)
                   VALUES(?,?,?,?,?,?)""",
                (guest_id, data.host_id, data.plan_id, data.provider.lower(), plan["price_paisa"], key),
            )
        except Exception:
            existing = c.execute("SELECT id,status FROM payments WHERE idempotency_key=?", (key,)).fetchone()
            return {"payment_id": existing["id"], "status": existing["status"], "duplicate_request": True}
    return {
        "payment_id": cur.lastrowid,
        "status": "pending",
        "message": "Awaiting verified provider checkout/webhook; internet access has not been granted.",
    }


@app.get("/audit-logs")
def audit_logs(limit: int = 100):
    limit = max(1, min(limit, 500))
    with connect() as c:
        rows = c.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def _ensure_guest(c, phone: str):
    row = c.execute("SELECT * FROM guests WHERE phone=?", (phone,)).fetchone()
    if row:
        if not row["alias"]:
            alias = f"Guest #{1000 + row['id']}"
            c.execute("UPDATE guests SET alias=? WHERE id=?", (alias, row["id"]))
            row = c.execute("SELECT * FROM guests WHERE id=?", (row["id"],)).fetchone()
        return row
    cur = c.execute("INSERT INTO guests(phone) VALUES(?)", (phone,))
    gid = cur.lastrowid
    alias = f"Guest #{1000 + gid}"
    c.execute("UPDATE guests SET alias=? WHERE id=?", (alias, gid))
    return c.execute("SELECT * FROM guests WHERE id=?", (gid,)).fetchone()


def _get_or_create_trial_plan(c) -> int:
    row = c.execute("SELECT id FROM plans WHERE price_paisa=0 AND duration_minutes=30").fetchone()
    if row:
        return row["id"]
    cur = c.execute(
        """INSERT INTO plans(name,price_paisa,duration_minutes,speed_mbps,data_mb,device_limit,active)
           VALUES(?,?,?,?,?,?,0)""",
        ("ফ্রি ট্রায়াল (৩০ মি.)", 0, 30, 5.0, 200, 1),
    )
    return cur.lastrowid


def _activate_or_extend_session(c, guest_id: int, ap_id: int, plan_id: int, duration_minutes: int) -> dict:
    now = datetime.now()
    active = c.execute(
        """SELECT * FROM sessions
           WHERE guest_id=? AND status='active' AND expires_at > ?
           ORDER BY id DESC LIMIT 1""",
        (guest_id, now.isoformat(timespec="seconds")),
    ).fetchone()
    if active:
        base_dt = datetime.fromisoformat(active["expires_at"])
        new_exp = (base_dt + timedelta(minutes=duration_minutes)).isoformat(timespec="seconds")
        c.execute(
            "UPDATE sessions SET expires_at=?, plan_id=?, access_point_id=? WHERE id=?",
            (new_exp, plan_id, ap_id, active["id"]),
        )
        return {"session_id": active["id"], "expires_at": new_exp, "extended": True}

    new_exp = (now + timedelta(minutes=duration_minutes)).isoformat(timespec="seconds")
    cur = c.execute(
        "INSERT INTO sessions(guest_id, access_point_id, plan_id, started_at, expires_at, status) VALUES(?,?,?,?,?,?)",
        (guest_id, ap_id, plan_id, now.isoformat(timespec="seconds"), new_exp, "active"),
    )
    return {"session_id": cur.lastrowid, "expires_at": new_exp, "extended": False}


@app.post("/guest/otp/send")
def send_otp(data: OtpSendIn):
    phone = data.phone.strip()
    code = str(secrets.randbelow(900000) + 100000)
    expires_at = (datetime.now() + timedelta(minutes=5)).isoformat(timespec="seconds")
    with connect() as c:
        c.execute(
            "INSERT INTO otp_codes(phone, code, role, expires_at) VALUES(?,?,?,?)",
            (phone, code, data.role, expires_at),
        )
        c.execute(
            "INSERT INTO audit_logs(actor, action, details) VALUES(?,?,?)",
            ("guest_auth", "otp.requested", f"role={data.role};phone_tail={phone[-4:]}"),
        )
    resp = {
        "ok": True,
        "expires_at": expires_at,
        "message": "SMS gateway কনফিগার করা থাকলে OTP ফোনে পাঠানো হবে।",
    }
    if _is_dev_mode():
        resp["demo_otp"] = code
    return resp


@app.post("/guest/otp/verify")
def verify_otp(data: OtpVerifyIn):
    phone = data.phone.strip()
    now_iso = datetime.now().isoformat(timespec="seconds")
    with connect() as c:
        otp = c.execute(
            """SELECT * FROM otp_codes
               WHERE phone=? AND code=? AND verified=0 AND expires_at >= ?
               ORDER BY id DESC LIMIT 1""",
            (phone, data.code.strip(), now_iso),
        ).fetchone()
        if not otp:
            raise HTTPException(400, "ভুল বা মেয়াদোত্তীর্ণ OTP কোড।")
        c.execute("UPDATE otp_codes SET verified=1 WHERE id=?", (otp["id"],))
        guest = _ensure_guest(c, phone)
        if guest["blocked"]:
            raise HTTPException(403, "এই নম্বরটি হোস্ট দ্বারা ব্লক করা হয়েছে।")
    return {
        "ok": True,
        "guest": {
            "id": guest["id"],
            "alias": guest["alias"],
            "trial_used": bool(guest["trial_used"]),
            "blocked": bool(guest["blocked"]),
        },
    }


@app.post("/guest/trial/activate")
def activate_trial(data: TrialActivateIn):
    phone = data.guest_phone.strip()
    with connect() as c:
        ap = c.execute("SELECT id, sharing_enabled, status FROM access_points WHERE id=?", (data.access_point_id,)).fetchone()
        if not ap:
            raise HTTPException(404, "Access point not found")
        if not ap["sharing_enabled"]:
            raise HTTPException(409, "হোস্ট বর্তমানে Wi-Fi শেয়ারিং বন্ধ রেখেছেন।")
        guest = _ensure_guest(c, phone)
        if guest["blocked"]:
            raise HTTPException(403, "এই নম্বরটি ব্লক করা আছে।")
        if guest["trial_used"]:
            raise HTTPException(409, "ফ্রি ট্রায়াল একবারই নেওয়া যায়। অনুগ্রহ করে একটি প্যাক কিনুন।")
        trial_plan_id = _get_or_create_trial_plan(c)
        sess = _activate_or_extend_session(c, guest["id"], ap["id"], trial_plan_id, 30)
        c.execute("UPDATE guests SET trial_used=1 WHERE id=?", (guest["id"],))
        c.execute(
            "INSERT INTO audit_logs(actor, action, details) VALUES(?,?,?)",
            (guest["alias"], "trial.activated", f"ap_id={ap['id']};session_id={sess['session_id']}"),
        )
    return {"ok": True, "trial_minutes": 30, "trial_mb": 200, **sess}


@app.post("/payments/{payment_id}/verify-demo")
def verify_payment_demo(payment_id: int, data: DemoVerifyPaymentIn):
    if not _is_dev_mode():
        raise HTTPException(403, "Demo payment verification is disabled outside development mode.")
    with connect() as c:
        pay = c.execute("SELECT * FROM payments WHERE id=?", (payment_id,)).fetchone()
        if not pay:
            raise HTTPException(404, "Payment not found")
        if pay["status"] == "paid":
            return {"ok": True, "already_paid": True, "payment_id": payment_id}
        ap = c.execute("SELECT id, sharing_enabled FROM access_points WHERE id=?", (data.access_point_id,)).fetchone()
        if not ap:
            raise HTTPException(404, "Access point not found")
        if not ap["sharing_enabled"]:
            raise HTTPException(409, "হোস্ট বর্তমানে শেয়ারিং বন্ধ রেখেছেন।")
        guest = c.execute("SELECT * FROM guests WHERE id=?", (pay["guest_id"],)).fetchone()
        if guest and guest["blocked"]:
            raise HTTPException(403, "এই গেস্ট নম্বরটি ব্লক করা আছে।")
        plan = c.execute("SELECT * FROM plans WHERE id=?", (pay["plan_id"],)).fetchone()
        txn_id = f"DEMO-{uuid4().hex[:10].upper()}"
        c.execute(
            "UPDATE payments SET status='paid', provider_txn_id=? WHERE id=?",
            (txn_id, payment_id),
        )
        sess = _activate_or_extend_session(c, pay["guest_id"], ap["id"], plan["id"], plan["duration_minutes"])
        c.execute(
            "INSERT INTO audit_logs(actor, action, details) VALUES(?,?,?)",
            ("payment_demo", "payment.verified", f"payment_id={payment_id};txn={txn_id};extended={sess['extended']}"),
        )
    return {"ok": True, "payment_id": payment_id, "provider_txn_id": txn_id, "mode": "dev_demo", **sess}


@app.get("/guest/dashboard")
def guest_dashboard(phone: str):
    phone_clean = phone.strip()
    now = datetime.now()
    now_iso = now.isoformat(timespec="seconds")
    fourteen_days_ago = (now - timedelta(days=14)).isoformat(timespec="seconds")
    month_start = now.strftime("%Y-%m-01")
    with connect() as c:
        guest = _ensure_guest(c, phone_clean)
        active = c.execute(
            """SELECT s.*, p.name plan_name, p.data_mb, p.speed_mbps, a.name ap_name, a.guest_ssid
               FROM sessions s
               JOIN plans p ON p.id=s.plan_id
               JOIN access_points a ON a.id=s.access_point_id
               WHERE s.guest_id=? AND s.status='active' AND s.expires_at > ?
               ORDER BY s.id DESC LIMIT 1""",
            (guest["id"], now_iso),
        ).fetchone()
        active_info = None
        if active:
            rem_min = max(0, int((datetime.fromisoformat(active["expires_at"]) - now).total_seconds() // 60))
            active_info = {
                "session_id": active["id"],
                "plan_name": active["plan_name"],
                "ap_name": active["ap_name"],
                "guest_ssid": active["guest_ssid"],
                "speed_mbps": active["speed_mbps"],
                "remaining_minutes": rem_min,
                "remaining_mb": max(0, active["data_mb"] - active["data_used_mb"]),
                "expires_at": active["expires_at"],
            }
        usage_14 = c.execute(
            "SELECT COALESCE(SUM(data_used_mb),0) total_mb FROM sessions WHERE guest_id=? AND started_at >= ?",
            (guest["id"], fourteen_days_ago),
        ).fetchone()["total_mb"]
        monthly_spend = c.execute(
            """SELECT COALESCE(SUM(amount_paisa),0) total_paisa FROM payments
               WHERE guest_id=? AND status='paid' AND created_at >= ?""",
            (guest["id"], month_start),
        ).fetchone()["total_paisa"]
        recent = c.execute(
            """SELECT s.id, a.name ap_name, a.guest_ssid, p.name plan_name, s.started_at, s.expires_at, s.status
               FROM sessions s
               JOIN access_points a ON a.id=s.access_point_id
               JOIN plans p ON p.id=s.plan_id
               WHERE s.guest_id=? ORDER BY s.id DESC LIMIT 10""",
            (guest["id"],),
        ).fetchall()
    return {
        "guest": {
            "id": guest["id"],
            "alias": guest["alias"],
            "trial_used": bool(guest["trial_used"]),
            "blocked": bool(guest["blocked"]),
        },
        "active_session": active_info,
        "last_14_days_mb": usage_14,
        "monthly_spend_paisa": monthly_spend,
        "recent_connections": [dict(r) for r in recent],
        "privacy_note": "Client Isolation ও ছদ্মনাম সক্রিয় — পাশের গেস্ট বা হোস্ট আপনার ফোন নম্বর বা ডিভাইস দেখতে পান না।",
    }


@app.get("/host/dashboard")
def host_dashboard(host_id: int = 1):
    now_iso = datetime.now().isoformat(timespec="seconds")
    with connect() as c:
        host = c.execute("SELECT * FROM hosts WHERE id=?", (host_id,)).fetchone()
        if not host:
            raise HTTPException(404, "Host not found")
        aps = c.execute(
            """SELECT a.*, h.name host_name FROM access_points a
               JOIN hosts h ON h.id=a.host_id WHERE a.host_id=? ORDER BY a.id ASC""",
            (host_id,),
        ).fetchall()
        gross = c.execute(
            "SELECT COALESCE(SUM(amount_paisa),0) total FROM payments WHERE host_id=? AND status='paid'",
            (host_id,),
        ).fetchone()["total"]
        paid_out = c.execute(
            "SELECT COALESCE(SUM(amount_paisa),0) total FROM payout_requests WHERE host_id=?",
            (host_id,),
        ).fetchone()["total"]
        rate = float(host["commission_rate"])
        host_share = int(round(gross * (rate / 100.0)))
        active_guests = c.execute(
            """SELECT s.id session_id, g.id guest_id, g.alias, g.blocked, p.name plan_name,
                      s.started_at, s.expires_at
               FROM sessions s
               JOIN guests g ON g.id=s.guest_id
               JOIN plans p ON p.id=s.plan_id
               JOIN access_points a ON a.id=s.access_point_id
               WHERE a.host_id=? AND s.status='active' AND s.expires_at > ?
               ORDER BY s.id DESC""",
            (host_id, now_iso),
        ).fetchall()
        ap_ids = [r["id"] for r in aps]
        devices = []
        if ap_ids:
            placeholders = ",".join("?" for _ in ap_ids)
            devices = c.execute(
                f"SELECT * FROM home_devices WHERE access_point_id IN ({placeholders}) ORDER BY id DESC",
                ap_ids,
            ).fetchall()
        payouts = c.execute(
            "SELECT * FROM payout_requests WHERE host_id=? ORDER BY id DESC LIMIT 20",
            (host_id,),
        ).fetchall()
    return {
        "host": dict(host),
        "access_points": [_sanitize_ap_row(r) for r in aps],
        "earnings": {
            "gross_sales_paisa": gross,
            "commission_rate": rate,
            "host_share_paisa": host_share,
            "paid_out_paisa": paid_out,
            "available_paisa": max(0, host_share - paid_out),
        },
        "active_guests": [dict(g) for g in active_guests],
        "home_devices": [dict(d) for d in devices],
        "payout_requests": [dict(p) for p in payouts],
    }


@app.post("/access-points/{ap_id}/cudy/probe")
def cudy_probe(ap_id: int):
    with connect() as c:
        row = c.execute("SELECT router_ip FROM access_points WHERE id=?", (ap_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Access point not found")
    try:
        return probe_cudy_router(row["router_ip"])
    except RouterSyncError as exc:
        raise HTTPException(400, str(exc))


@app.post("/access-points/{ap_id}/cudy/provision")
def cudy_provision(ap_id: int, data: CudyProvisionIn):
    try:
        return provision_cudy_router(ap_id, demo_mode=data.demo_mode)
    except RouterSyncError as exc:
        if "not found" in str(exc).lower():
            raise HTTPException(404, str(exc))
        raise HTTPException(400, str(exc))


@app.put("/access-points/{ap_id}/host-controls")
def update_host_controls(ap_id: int, data: HostControlsIn):
    now = datetime.now().isoformat(timespec="seconds")
    with connect() as c:
        row = c.execute("SELECT * FROM access_points WHERE id=?", (ap_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Access point not found")
        next_sharing = row["sharing_enabled"] if data.sharing_enabled is None else int(data.sharing_enabled)
        if next_sharing and row["status"] != "provisioned":
            raise HTTPException(409, "আগে Cudy রাউটার Provision (বা Demo Mode সক্রিয়) করুন।")
        c.execute(
            """UPDATE access_points
               SET sharing_enabled=?, schedule_enabled=?, schedule_start=?, schedule_end=?,
                   max_guests=?, guest_speed_mbps=?, host_priority=?,
                   client_isolation=?, lan_isolation=?, new_device_alert=?,
                   require_device_approval=?, updated_at=?
               WHERE id=?""",
            (
                next_sharing,
                int(data.schedule_enabled),
                data.schedule_start.strip(),
                data.schedule_end.strip(),
                data.max_guests,
                data.guest_speed_mbps,
                int(data.host_priority),
                int(data.client_isolation),
                int(data.lan_isolation),
                int(data.new_device_alert),
                int(data.require_device_approval),
                now,
                ap_id,
            ),
        )
        c.execute(
            "INSERT INTO audit_logs(actor, action, details) VALUES(?,?,?)",
            (
                "host",
                "host_controls.updated",
                f"ap_id={ap_id};sharing={bool(next_sharing)};schedule={data.schedule_start}-{data.schedule_end};max={data.max_guests}",
            ),
        )
        updated = c.execute(
            """SELECT a.*,h.name host_name FROM access_points a
               JOIN hosts h ON h.id=a.host_id WHERE a.id=?""",
            (ap_id,),
        ).fetchone()

    router_push = {"pushed": False, "mode": "skipped"}
    if updated["router_ip"] and updated["router_password"] and updated["router_adapter"] != "manual":
        try:
            router_push = push_cudy_guest_state(
                adapter=updated["router_adapter"],
                router_ip=updated["router_ip"],
                username=updated["router_username"] or "admin",
                password=updated["router_password"],
                guest_ssid=updated["guest_ssid"],
                guest_password=updated["guest_password"],
                enabled=bool(updated["sharing_enabled"]),
                client_isolation=bool(updated["client_isolation"]),
            )
        except RouterSyncError as exc:
            router_push = {"pushed": False, "mode": "error", "note": str(exc)}

    res = _sanitize_ap_row(updated)
    res["router_push"] = router_push
    return res


@app.post("/access-points/{ap_id}/private-wifi/rotate")
def rotate_private_wifi(ap_id: int, data: PrivateWifiRotateIn):
    alphabet = string.ascii_letters + string.digits
    new_pw = (data.custom_password or "").strip() or (
        "Shadhin@" + "".join(secrets.choice(alphabet) for _ in range(8))
    )
    now = datetime.now().isoformat(timespec="seconds")
    with connect() as c:
        row = c.execute("SELECT * FROM access_points WHERE id=?", (ap_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Access point not found")
        ssid = (data.private_ssid or "").strip() or row["private_ssid"] or "Home-Private-WiFi"
        c.execute(
            "UPDATE access_points SET private_ssid=?, private_password=?, updated_at=? WHERE id=?",
            (ssid, new_pw, now, ap_id),
        )
        c.execute(
            "INSERT INTO audit_logs(actor, action, details) VALUES(?,?,?)",
            ("host", "private_wifi.password_rotated", f"ap_id={ap_id};ssid={ssid}"),
        )
    qr_payload = f"WIFI:T:WPA;S:{ssid};P:{new_pw};;"
    return {
        "ok": True,
        "private_ssid": ssid,
        "private_password": new_pw,
        "wifi_qr_payload": qr_payload,
        "qr_png_base64": _make_qr_base64(qr_payload),
    }


@app.post("/host/guests/{guest_id}/block")
def block_guest(guest_id: int, data: GuestBlockIn):
    with connect() as c:
        guest = c.execute("SELECT * FROM guests WHERE id=?", (guest_id,)).fetchone()
        if not guest:
            raise HTTPException(404, "Guest not found")
        c.execute("UPDATE guests SET blocked=? WHERE id=?", (int(data.blocked), guest_id))
        if data.blocked:
            c.execute("UPDATE sessions SET status='terminated' WHERE guest_id=? AND status='active'", (guest_id,))
        c.execute(
            "INSERT INTO audit_logs(actor, action, details) VALUES(?,?,?)",
            ("host", "guest.blocked" if data.blocked else "guest.unblocked", f"alias={guest['alias']}"),
        )
    return {"ok": True, "guest_id": guest_id, "alias": guest["alias"], "blocked": data.blocked}


@app.post("/host/devices/simulate-alert")
def simulate_home_device_alert(data: SimulateDeviceIn):
    mac = (data.mac_address or "").strip() or ":".join(f"{secrets.randbelow(256):02X}" for _ in range(6))
    ip = (data.ip_address or "").strip() or f"192.168.10.{100 + secrets.randbelow(100)}"
    with connect() as c:
        if not c.execute("SELECT id FROM access_points WHERE id=?", (data.access_point_id,)).fetchone():
            raise HTTPException(404, "Access point not found")
        c.execute(
            """INSERT OR REPLACE INTO home_devices
               (access_point_id, device_name, mac_address, ip_address, status)
               VALUES(?,?,?,?,?)""",
            (data.access_point_id, data.device_name, mac, ip, "pending"),
        )
        dev = c.execute(
            "SELECT * FROM home_devices WHERE access_point_id=? AND mac_address=?",
            (data.access_point_id, mac),
        ).fetchone()
        c.execute(
            "INSERT INTO audit_logs(actor, action, details) VALUES(?,?,?)",
            ("security", "home_device.new_alert", f"device={data.device_name};mac={mac}"),
        )
    return dict(dev)


@app.post("/host/devices/{device_id}/action")
def home_device_action(device_id: int, data: DeviceActionIn):
    if data.action not in {"approved", "blocked"}:
        raise HTTPException(400, "Action must be 'approved' or 'blocked'")
    with connect() as c:
        dev = c.execute("SELECT * FROM home_devices WHERE id=?", (device_id,)).fetchone()
        if not dev:
            raise HTTPException(404, "Device not found")
        c.execute("UPDATE home_devices SET status=? WHERE id=?", (data.action, device_id))
        c.execute(
            "INSERT INTO audit_logs(actor, action, details) VALUES(?,?,?)",
            ("host", f"home_device.{data.action}", f"mac={dev['mac_address']}"),
        )
    return {"ok": True, "device_id": device_id, "status": data.action}


@app.post("/host/payouts")
def request_payout(data: PayoutRequestIn):
    provider = data.provider.strip().lower()
    if provider not in {"bkash", "nagad"}:
        raise HTTPException(400, "Payout provider must be bkash or nagad")
    dash = host_dashboard(data.host_id)
    avail = dash["earnings"]["available_paisa"]
    amount = avail if data.amount_paisa is None else data.amount_paisa
    if amount <= 0 or amount > avail:
        raise HTTPException(400, "পর্যাপ্ত উত্তোলনযোগ্য ব্যালেন্স নেই।")
    with connect() as c:
        cur = c.execute(
            "INSERT INTO payout_requests(host_id, provider, account_phone, amount_paisa) VALUES(?,?,?,?)",
            (data.host_id, provider, data.account_phone.strip(), amount),
        )
        c.execute(
            "INSERT INTO audit_logs(actor, action, details) VALUES(?,?,?)",
            ("host", "payout.requested", f"host_id={data.host_id};provider={provider};amount_paisa={amount}"),
        )
    return {"ok": True, "payout_id": cur.lastrowid, "amount_paisa": amount, "status": "requested"}

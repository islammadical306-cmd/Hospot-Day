import json
import os
import sqlite3
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from fastapi.testclient import TestClient

# Point DATABASE_PATH to a dedicated temp file before importing backend modules
_TMP_DIR = tempfile.TemporaryDirectory()
_TEST_DB = str(Path(_TMP_DIR.name) / "test_hotspot_day.db")
os.environ["DATABASE_PATH"] = _TEST_DB

from backend import database  # noqa: E402
from backend.main import app  # noqa: E402
from backend.router_sync import RouterSyncWorker  # noqa: E402


class _MockRouterState:
    guest_ssid = "GEST"
    guest_password = "Ruhul78485@@"
    expected_user = "admin"
    expected_pass = "router-secret-123"


def _make_ubus_handler(state: _MockRouterState):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            method = body.get("params", [None, None, None])[2]
            if method == "login":
                creds = body["params"][3]
                if creds.get("username") == state.expected_user and creds.get("password") == state.expected_pass:
                    resp = {"jsonrpc": "2.0", "id": body["id"], "result": [0, {"ubus_rpc_session": "tok-123"}]}
                else:
                    resp = {"jsonrpc": "2.0", "id": body["id"], "result": [6]}
            elif method == "get":
                tok = body["params"][0]
                if tok != "tok-123":
                    resp = {"jsonrpc": "2.0", "id": body["id"], "result": [6]}
                else:
                    resp = {
                        "jsonrpc": "2.0",
                        "id": body["id"],
                        "result": [
                            0,
                            {
                                "values": {
                                    "default_radio0": {
                                        ".type": "wifi-iface",
                                        "network": "lan",
                                        "ssid": "HomeWiFi",
                                        "key": "HomePass123",
                                    },
                                    "guest_radio0": {
                                        ".type": "wifi-iface",
                                        "network": "guest",
                                        "ssid": state.guest_ssid,
                                        "key": state.guest_password,
                                    },
                                }
                            },
                        ],
                    }
            else:
                resp = {"jsonrpc": "2.0", "id": body.get("id", 1), "result": [1]}

            raw = json.dumps(resp).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    return Handler


def _make_luci_handler(state: _MockRouterState):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(length).decode("utf-8")
            if self.path == "/cgi-bin/luci":
                from urllib.parse import parse_qs

                form = parse_qs(raw_body)
                user = form.get("luci_username", [""])[0]
                pw = form.get("luci_password", [""])[0]
                if user == state.expected_user and pw == state.expected_pass:
                    self.send_response(302)
                    self.send_header("Set-Cookie", "sysauth=abc123; Path=/")
                    self.send_header("Location", "/cgi-bin/luci/;stok=stok999/admin/status/overview")
                    self.end_headers()
                    return
                self.send_response(403)
                self.end_headers()
                self.wfile.write(b"Invalid credentials")
                return
            self.send_response(404)
            self.end_headers()

        def do_GET(self):
            cookie = self.headers.get("Cookie", "")
            if "sysauth=abc123" not in cookie:
                self.send_response(403)
                self.end_headers()
                return
            if self.path.endswith("/admin/network/guest"):
                html_doc = f"""
                <html><body><form>
                  <input name="cbid.wireless.guest0.ssid" value="{state.guest_ssid}" />
                  <input name="cbid.wireless.guest0.key" value="{state.guest_password}" />
                </form></body></html>
                """.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.send_header("Content-Length", str(len(html_doc)))
                self.end_headers()
                self.wfile.write(html_doc)
                return
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"<html><body>LuCI OK</body></html>")

    return Handler


class GuestNetworkSyncTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        database.DB_PATH = _TEST_DB
        cls.client = TestClient(app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)
        _TMP_DIR.cleanup()

    def test_01_initial_seed_persists_gest_and_password(self):
        resp = self.client.get("/access-points")
        self.assertEqual(resp.status_code, 200)
        aps = resp.json()
        self.assertGreaterEqual(len(aps), 1)
        ap = aps[0]
        self.assertEqual(ap["guest_ssid"], "GEST")
        self.assertEqual(ap["guest_password"], "Ruhul78485@@")
        self.assertNotIn("router_password", ap)

        # Verify direct SQLite persistence
        con = sqlite3.connect(_TEST_DB)
        row = con.execute("SELECT guest_ssid, guest_password FROM access_points WHERE id=?", (ap["id"],)).fetchone()
        con.close()
        self.assertEqual(row, ("GEST", "Ruhul78485@@"))

    def test_02_openwrt_ubus_sync_detects_router_password_change(self):
        state = _MockRouterState()
        state.guest_password = "ChangedOnRouter#2026"
        server = HTTPServer(("127.0.0.1", 0), _make_ubus_handler(state))
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        try:
            port = server.server_address[1]
            ap_id = self.client.get("/access-points").json()[0]["id"]
            upd = self.client.put(
                f"/access-points/{ap_id}/guest-network",
                json={
                    "guest_ssid": "GEST",
                    "guest_password": "Ruhul78485@@",
                    "router_ip": f"http://127.0.0.1:{port}",
                    "router_adapter": "openwrt_ubus",
                    "router_username": "admin",
                    "router_password": "router-secret-123",
                    "auto_sync_enabled": False,
                    "sync_interval_seconds": 30,
                },
            )
            self.assertEqual(upd.status_code, 200)
            self.assertTrue(upd.json()["has_router_password"])

            sync_resp = self.client.post(f"/access-points/{ap_id}/sync")
            self.assertEqual(sync_resp.status_code, 200)
            body = sync_resp.json()
            self.assertTrue(body["ok"])
            self.assertTrue(body["changed"])
            self.assertEqual(body["guest_password"], "ChangedOnRouter#2026")

            # Ensure DB updated permanently
            ap_after = self.client.get("/access-points").json()[0]
            self.assertEqual(ap_after["guest_password"], "ChangedOnRouter#2026")
            self.assertEqual(ap_after["last_sync_status"], "synced_updated")
        finally:
            server.shutdown()
            server.server_close()

    def test_03_cudy_luci_sync_and_error_preserves_saved_password(self):
        state = _MockRouterState()
        state.guest_password = "CudyNewPass@99"
        server = HTTPServer(("127.0.0.1", 0), _make_luci_handler(state))
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        try:
            port = server.server_address[1]
            ap_id = self.client.get("/access-points").json()[0]["id"]
            self.client.put(
                f"/access-points/{ap_id}/guest-network",
                json={
                    "guest_ssid": "GEST",
                    "guest_password": "Ruhul78485@@",
                    "router_ip": f"http://127.0.0.1:{port}",
                    "router_adapter": "cudy_luci",
                    "router_username": "admin",
                    "router_password": "router-secret-123",
                    "auto_sync_enabled": False,
                    "sync_interval_seconds": 30,
                },
            )
            sync_resp = self.client.post(f"/access-points/{ap_id}/sync")
            self.assertEqual(sync_resp.status_code, 200)
            self.assertTrue(sync_resp.json()["ok"])
            self.assertEqual(sync_resp.json()["guest_password"], "CudyNewPass@99")

            # Wrong router password should record error without wiping guest_password
            self.client.put(
                f"/access-points/{ap_id}/guest-network",
                json={
                    "guest_ssid": "GEST",
                    "guest_password": "CudyNewPass@99",
                    "router_ip": f"http://127.0.0.1:{port}",
                    "router_adapter": "cudy_luci",
                    "router_username": "admin",
                    "router_password": "wrong-password",
                    "auto_sync_enabled": False,
                    "sync_interval_seconds": 30,
                },
            )
            err_resp = self.client.post(f"/access-points/{ap_id}/sync")
            self.assertEqual(err_resp.status_code, 200)
            self.assertFalse(err_resp.json()["ok"])
            self.assertEqual(err_resp.json()["status"], "error")
            ap_after = self.client.get("/access-points").json()[0]
            self.assertEqual(ap_after["guest_password"], "CudyNewPass@99")
        finally:
            server.shutdown()
            server.server_close()

    def test_04_background_worker_auto_updates_password(self):
        state = _MockRouterState()
        state.guest_password = "AutoWorkerPass!77"
        server = HTTPServer(("127.0.0.1", 0), _make_ubus_handler(state))
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        worker = RouterSyncWorker(poll_tick_seconds=0.2)
        try:
            port = server.server_address[1]
            ap_id = self.client.get("/access-points").json()[0]["id"]
            self.client.put(
                f"/access-points/{ap_id}/guest-network",
                json={
                    "guest_ssid": "GEST",
                    "guest_password": "Ruhul78485@@",
                    "router_ip": f"http://127.0.0.1:{port}",
                    "router_adapter": "openwrt_ubus",
                    "router_username": "admin",
                    "router_password": "router-secret-123",
                    "auto_sync_enabled": True,
                    "sync_interval_seconds": 10,
                },
            )
            worker.start()
            deadline = time.time() + 4.0
            updated_pw = None
            while time.time() < deadline:
                ap = self.client.get("/access-points").json()[0]
                if ap["guest_password"] == "AutoWorkerPass!77":
                    updated_pw = ap["guest_password"]
                    break
                time.sleep(0.15)
            self.assertEqual(updated_pw, "AutoWorkerPass!77")
        finally:
            worker.stop()
            server.shutdown()
            server.server_close()

    def test_05_webhook_sync_updates_password_and_logs_audit(self):
        ap_id = self.client.get("/access-points").json()[0]["id"]
        resp = self.client.post(
            f"/access-points/{ap_id}/sync-webhook",
            json={"guest_ssid": "GEST", "guest_password": "Ruhul78485@@"},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.json()["ok"])
        ap = self.client.get("/access-points").json()[0]
        self.assertEqual(ap["guest_ssid"], "GEST")
        self.assertEqual(ap["guest_password"], "Ruhul78485@@")

    def test_06_root_and_portal_serve_shadhin_hotspot_html(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("text/html", resp.headers.get("content-type", ""))
        self.assertIn("স্বাধীন হটস্পট", resp.text)
        self.assertIn("Guest Network", resp.text)

        portal = self.client.get("/portal")
        self.assertEqual(portal.status_code, 200)
        self.assertIn("স্বাধীন হটস্পট", portal.text)

    def test_07_guest_otp_trial_payment_and_early_renewal(self):
        ap = self.client.get("/access-points").json()[0]
        ap_id = ap["id"]
        # Provision in demo mode and turn sharing ON
        prov = self.client.post(f"/access-points/{ap_id}/cudy/provision", json={"demo_mode": True})
        self.assertEqual(prov.status_code, 200)
        ctrl = self.client.put(
            f"/access-points/{ap_id}/host-controls",
            json={
                "sharing_enabled": True,
                "schedule_enabled": True,
                "schedule_start": "09:00",
                "schedule_end": "22:00",
                "max_guests": 10,
                "guest_speed_mbps": 5,
                "host_priority": True,
                "client_isolation": True,
                "lan_isolation": True,
            },
        )
        self.assertEqual(ctrl.status_code, 200)
        self.assertTrue(ctrl.json()["sharing_enabled"])

        # OTP send & verify
        phone = "01711223344"
        otp_send = self.client.post("/guest/otp/send", json={"phone": phone, "role": "guest"})
        self.assertEqual(otp_send.status_code, 200)
        code = otp_send.json()["demo_otp"]
        otp_ver = self.client.post("/guest/otp/verify", json={"phone": phone, "code": code})
        self.assertEqual(otp_ver.status_code, 200)
        self.assertTrue(otp_ver.json()["guest"]["alias"].startswith("Guest #"))

        # Free trial once
        tr1 = self.client.post("/guest/trial/activate", json={"guest_phone": phone, "access_point_id": ap_id})
        self.assertEqual(tr1.status_code, 200)
        self.assertEqual(tr1.json()["trial_minutes"], 30)
        tr2 = self.client.post("/guest/trial/activate", json={"guest_phone": phone, "access_point_id": ap_id})
        self.assertEqual(tr2.status_code, 409)

        # Paid plan + early renewal extends existing session
        plan = self.client.get("/plans").json()[0]
        intent = self.client.post(
            "/payments/intents",
            json={"guest_phone": phone, "host_id": ap["host_id"], "plan_id": plan["id"], "provider": "bkash"},
        )
        self.assertEqual(intent.status_code, 200)
        pid = intent.json()["payment_id"]
        ver = self.client.post(f"/payments/{pid}/verify-demo", json={"access_point_id": ap_id})
        self.assertEqual(ver.status_code, 200)
        self.assertTrue(ver.json()["extended"])

        gdash = self.client.get(f"/guest/dashboard?phone={phone}").json()
        self.assertGreaterEqual(gdash["active_session"]["remaining_minutes"], 80)

    def test_08_host_privacy_earnings_block_security_and_qr(self):
        ap = self.client.get("/access-points").json()[0]
        ap_id = ap["id"]
        hdash = self.client.get(f"/host/dashboard?host_id={ap['host_id']}").json()
        self.assertGreater(hdash["earnings"]["gross_sales_paisa"], 0)
        self.assertEqual(
            hdash["earnings"]["host_share_paisa"],
            round(hdash["earnings"]["gross_sales_paisa"] * 0.30),
        )
        # Ensure host never sees guest phone numbers
        self.assertGreaterEqual(len(hdash["active_guests"]), 1)
        guest_entry = hdash["active_guests"][0]
        self.assertNotIn("phone", guest_entry)
        self.assertTrue(guest_entry["alias"].startswith("Guest #"))

        # Host requests payout
        payout = self.client.post(
            "/host/payouts",
            json={"host_id": ap["host_id"], "provider": "bkash", "account_phone": "01700000000"},
        )
        self.assertEqual(payout.status_code, 200)

        # Host blocks guest in 1 click -> terminates active session
        blk = self.client.post(f"/host/guests/{guest_entry['guest_id']}/block", json={"blocked": True})
        self.assertEqual(blk.status_code, 200)
        hdash_after = self.client.get(f"/host/dashboard?host_id={ap['host_id']}").json()
        self.assertEqual(len(hdash_after["active_guests"]), 0)

        # Rotate private Wi-Fi password + QR
        rot = self.client.post(f"/access-points/{ap_id}/private-wifi/rotate", json={"private_ssid": "ChachaHome"})
        self.assertEqual(rot.status_code, 200)
        self.assertIn("WIFI:T:WPA;S:ChachaHome;P:", rot.json()["wifi_qr_payload"])
        self.assertTrue(rot.json()["qr_png_base64"])

        # Home device alert & approve
        dev = self.client.post("/host/devices/simulate-alert", json={"access_point_id": ap_id, "device_name": "Neighbor Phone"}).json()
        act = self.client.post(f"/host/devices/{dev['id']}/action", json={"action": "blocked"})
        self.assertEqual(act.status_code, 200)
        self.assertEqual(act.json()["status"], "blocked")


if __name__ == "__main__":
    unittest.main()

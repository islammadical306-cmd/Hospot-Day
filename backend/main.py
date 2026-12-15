
import os
from contextlib import asynccontextmanager
from datetime import datetime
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
    sync_access_point,
)
from .web_dashboard import DASHBOARD_HTML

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
    title="Hotspot Day API",
    version="0.1.0",
    description="Windows-first hotspot sharing platform foundation",
    lifespan=lifespan,
)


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


class PaymentIntentIn(BaseModel):
    guest_phone: str
    host_id: int
    plan_id: int
    provider: str
    idempotency_key: Optional[str] = None


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def web_dashboard():
    return DASHBOARD_HTML


@app.get("/health")
def health():
    return {"ok": True, "service": "hotspot-day-api", "version": "0.1.0"}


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

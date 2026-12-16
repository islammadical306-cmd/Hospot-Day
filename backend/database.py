
import os, sqlite3
from pathlib import Path

DB_PATH = os.getenv("DATABASE_PATH", str(Path(__file__).resolve().parent.parent / "hotspot_day.db"))

DEFAULT_GUEST_SSID = "GEST"
DEFAULT_GUEST_PASSWORD = "Ruhul78485@@"


class _ClosingConnection(sqlite3.Connection):
    """SQLite connection that commits/rolls back and closes on context exit."""

    def __exit__(self, exc_type, exc_val, exc_tb):
        try:
            return super().__exit__(exc_type, exc_val, exc_tb)
        finally:
            self.close()


def connect():
    con = sqlite3.connect(DB_PATH, factory=_ClosingConnection)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def _ensure_columns(c: sqlite3.Connection, table: str, migrations: list[tuple[str, str]]) -> None:
    """Safely add new columns to existing SQLite tables."""
    existing = {row["name"] for row in c.execute(f"PRAGMA table_info({table})").fetchall()}
    for col, col_def in migrations:
        if col not in existing:
            c.execute(f"ALTER TABLE {table} ADD COLUMN {col} {col_def}")


def _ensure_ap_columns(c: sqlite3.Connection) -> None:
    """Safely add guest-network, schedule, and security columns to access_points."""
    _ensure_columns(
        c,
        "access_points",
        [
            ("guest_password", "TEXT NOT NULL DEFAULT ''"),
            ("router_ip", "TEXT NOT NULL DEFAULT ''"),
            ("router_adapter", "TEXT NOT NULL DEFAULT 'cudy_luci'"),
            ("router_username", "TEXT NOT NULL DEFAULT 'admin'"),
            ("router_password", "TEXT NOT NULL DEFAULT ''"),
            ("auto_sync_enabled", "INTEGER NOT NULL DEFAULT 0"),
            ("sync_interval_seconds", "INTEGER NOT NULL DEFAULT 60"),
            ("last_synced_at", "TEXT DEFAULT ''"),
            ("last_sync_status", "TEXT NOT NULL DEFAULT 'not_configured'"),
            ("last_sync_error", "TEXT NOT NULL DEFAULT ''"),
            ("updated_at", "TEXT DEFAULT CURRENT_TIMESTAMP"),
            ("schedule_enabled", "INTEGER NOT NULL DEFAULT 0"),
            ("schedule_start", "TEXT NOT NULL DEFAULT '09:00'"),
            ("schedule_end", "TEXT NOT NULL DEFAULT '22:00'"),
            ("host_priority", "INTEGER NOT NULL DEFAULT 1"),
            ("client_isolation", "INTEGER NOT NULL DEFAULT 1"),
            ("lan_isolation", "INTEGER NOT NULL DEFAULT 1"),
            ("tunnel_exit_mode", "TEXT NOT NULL DEFAULT 'server_tunnel_pending'"),
            ("private_ssid", "TEXT NOT NULL DEFAULT 'Home-Private-WiFi'"),
            ("private_password", "TEXT NOT NULL DEFAULT ''"),
            ("new_device_alert", "INTEGER NOT NULL DEFAULT 1"),
            ("require_device_approval", "INTEGER NOT NULL DEFAULT 0"),
        ],
    )
    _ensure_columns(
        c,
        "guests",
        [
            ("alias", "TEXT NOT NULL DEFAULT ''"),
            ("trial_used", "INTEGER NOT NULL DEFAULT 0"),
            ("blocked", "INTEGER NOT NULL DEFAULT 0"),
        ],
    )


def init_db():
    with connect() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS hosts (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          name TEXT NOT NULL, phone TEXT NOT NULL UNIQUE,
          location TEXT DEFAULT '', status TEXT NOT NULL DEFAULT 'pending',
          commission_rate REAL NOT NULL DEFAULT 30,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS plans (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          name TEXT NOT NULL, price_paisa INTEGER NOT NULL,
          duration_minutes INTEGER NOT NULL, speed_mbps REAL NOT NULL,
          data_mb INTEGER NOT NULL, device_limit INTEGER NOT NULL,
          active INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS access_points (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          host_id INTEGER NOT NULL REFERENCES hosts(id),
          name TEXT NOT NULL, router_vendor TEXT DEFAULT '',
          router_model TEXT DEFAULT '', guest_ssid TEXT DEFAULT 'GEST',
          guest_password TEXT NOT NULL DEFAULT '',
          router_ip TEXT NOT NULL DEFAULT '',
          router_adapter TEXT NOT NULL DEFAULT 'cudy_luci',
          router_username TEXT NOT NULL DEFAULT 'admin',
          router_password TEXT NOT NULL DEFAULT '',
          auto_sync_enabled INTEGER NOT NULL DEFAULT 0,
          sync_interval_seconds INTEGER NOT NULL DEFAULT 60,
          last_synced_at TEXT DEFAULT '',
          last_sync_status TEXT NOT NULL DEFAULT 'not_configured',
          last_sync_error TEXT NOT NULL DEFAULT '',
          updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
          sharing_enabled INTEGER NOT NULL DEFAULT 0,
          max_guests INTEGER NOT NULL DEFAULT 8,
          guest_speed_mbps REAL NOT NULL DEFAULT 5,
          status TEXT NOT NULL DEFAULT 'unprovisioned'
        );
        CREATE TABLE IF NOT EXISTS guests (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          phone TEXT NOT NULL UNIQUE, created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS payments (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          guest_id INTEGER REFERENCES guests(id),
          host_id INTEGER REFERENCES hosts(id),
          plan_id INTEGER REFERENCES plans(id),
          provider TEXT NOT NULL, provider_txn_id TEXT,
          amount_paisa INTEGER NOT NULL,
          status TEXT NOT NULL DEFAULT 'pending',
          idempotency_key TEXT NOT NULL UNIQUE,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS sessions (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          guest_id INTEGER NOT NULL REFERENCES guests(id),
          access_point_id INTEGER NOT NULL REFERENCES access_points(id),
          plan_id INTEGER NOT NULL REFERENCES plans(id),
          started_at TEXT DEFAULT CURRENT_TIMESTAMP,
          expires_at TEXT NOT NULL, data_used_mb INTEGER NOT NULL DEFAULT 0,
          status TEXT NOT NULL DEFAULT 'active'
        );
        CREATE TABLE IF NOT EXISTS audit_logs (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          actor TEXT NOT NULL, action TEXT NOT NULL,
          details TEXT DEFAULT '', created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS otp_codes (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          phone TEXT NOT NULL,
          code TEXT NOT NULL,
          role TEXT NOT NULL DEFAULT 'guest',
          expires_at TEXT NOT NULL,
          verified INTEGER NOT NULL DEFAULT 0,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS home_devices (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          access_point_id INTEGER NOT NULL REFERENCES access_points(id),
          device_name TEXT NOT NULL,
          mac_address TEXT NOT NULL,
          ip_address TEXT DEFAULT '',
          status TEXT NOT NULL DEFAULT 'pending',
          first_seen_at TEXT DEFAULT CURRENT_TIMESTAMP,
          last_seen_at TEXT DEFAULT CURRENT_TIMESTAMP,
          UNIQUE(access_point_id, mac_address)
        );
        CREATE TABLE IF NOT EXISTS payout_requests (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          host_id INTEGER NOT NULL REFERENCES hosts(id),
          provider TEXT NOT NULL,
          account_phone TEXT NOT NULL,
          amount_paisa INTEGER NOT NULL,
          status TEXT NOT NULL DEFAULT 'requested',
          created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        """)
        _ensure_ap_columns(c)
        c.execute("UPDATE guests SET alias = 'Guest #' || (1000 + id) WHERE alias = ''")

        count = c.execute("SELECT COUNT(*) FROM plans").fetchone()[0]
        if count == 0:
            c.executemany("""INSERT INTO plans
              (name,price_paisa,duration_minutes,speed_mbps,data_mb,device_limit)
              VALUES (?,?,?,?,?,?)""", [
                ("১ ঘণ্টা",1000,60,5,1024,1),
                ("১ দিন",3000,1440,10,5120,2),
                ("৭ দিন",15000,10080,10,20480,2)
            ])

        host_count = c.execute("SELECT COUNT(*) FROM hosts").fetchone()[0]
        if host_count == 0:
            cur = c.execute(
                "INSERT INTO hosts(name,phone,location,status) VALUES(?,?,?,?)",
                ("Primary Host", "01700000000", "Local Router", "active"),
            )
            default_host_id = cur.lastrowid
        else:
            default_host_id = c.execute("SELECT id FROM hosts ORDER BY id ASC LIMIT 1").fetchone()["id"]

        ap_count = c.execute("SELECT COUNT(*) FROM access_points").fetchone()[0]
        if ap_count == 0:
            c.execute(
                """INSERT INTO access_points
                   (host_id, name, router_vendor, router_model, guest_ssid, guest_password,
                    router_adapter, last_sync_status)
                   VALUES(?,?,?,?,?,?,?,?)""",
                (
                    default_host_id,
                    "Main Guest Network",
                    "Cudy",
                    "WR1200",
                    DEFAULT_GUEST_SSID,
                    DEFAULT_GUEST_PASSWORD,
                    "cudy_luci",
                    "not_configured",
                ),
            )
            c.execute(
                "INSERT INTO audit_logs(actor,action,details) VALUES(?,?,?)",
                ("system", "guest_network.seeded", f"ssid={DEFAULT_GUEST_SSID}"),
            )

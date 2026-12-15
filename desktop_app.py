
import os
import platform
import re
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import messagebox, ttk

import requests

API = "http://127.0.0.1:8765"
BG, NAVY, BLUE = "#f2f5fa", "#101d36", "#2563eb"


def detect_gateway_ip():
    try:
        if platform.system().lower() == "windows":
            out = subprocess.check_output(["ipconfig"], text=True, errors="ignore")
            for block in re.split(r"\r?\n\r?\n", out):
                m = re.search(r"Default Gateway[ .]*:\s*([\d.]+)", block, re.I)
                if m and m.group(1) != "0.0.0.0":
                    return m.group(1)
    except Exception:
        pass
    return ""


class HotspotDay(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Hotspot Day | Windows Control Center")
        self.geometry("1120x760")
        self.minsize(960, 660)
        self.configure(bg=BG)
        self._current_view = "overview"
        self._refresh_job = None
        self._ap_cache = []
        self._selected_ap_id = None
        self._loaded_ap_signature = None
        self._build()
        self.refresh_dashboard()
        self._schedule_auto_refresh()

    def _build(self):
        side = tk.Frame(self, bg=NAVY, width=220)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        tk.Label(side, text="◉ HOTSPOT DAY", bg=NAVY, fg="white", font=("Segoe UI", 16, "bold")).pack(
            anchor="w", padx=18, pady=(25, 4)
        )
        tk.Label(side, text="WINDOWS CONTROL CENTER", bg=NAVY, fg="#a8b8d0", font=("Segoe UI", 8)).pack(
            anchor="w", padx=19, pady=(0, 25)
        )
        for name, fn in [
            ("Overview", self.refresh_dashboard),
            ("Hosts", self.show_hosts),
            ("Access Points", self.show_aps),
            ("Plans", self.show_plans),
            ("Payments", self.show_payments),
            ("Audit Logs", self.show_logs),
            ("Cudy WR1200 Setup", self.launch_cudy),
        ]:
            tk.Button(
                side,
                text=name,
                command=fn,
                anchor="w",
                bd=0,
                bg=NAVY,
                fg="white",
                activebackground="#243958",
                activeforeground="white",
                font=("Segoe UI", 10),
                padx=20,
                pady=13,
            ).pack(fill="x", padx=7, pady=2)
        main = tk.Frame(self, bg=BG)
        main.pack(side="left", fill="both", expand=True)
        head = tk.Frame(main, bg="white", height=66)
        head.pack(fill="x")
        head.pack_propagate(False)
        self.title_label = tk.Label(head, text="Overview", bg="white", fg="#1b2940", font=("Segoe UI", 18, "bold"))
        self.title_label.pack(side="left", padx=25)
        self.api_status = tk.Label(head, text="API checking…", bg="white", fg="#9a6b20", font=("Segoe UI", 9))
        self.api_status.pack(side="right", padx=25)
        self.body = tk.Frame(main, bg=BG)
        self.body.pack(fill="both", expand=True, padx=24, pady=22)

    def clear(self, title, view_name):
        self._current_view = view_name
        self.title_label.config(text=title)
        for w in self.body.winfo_children():
            w.destroy()

    def request(self, path, method="GET", json_data=None, silent=False):
        try:
            r = requests.request(method, API + path, json=json_data, timeout=6)
            r.raise_for_status()
            self.api_status.config(text="● API Connected", fg="#16865b")
            return r.json()
        except Exception as e:
            self.api_status.config(text="● API Offline", fg="#b91c1c")
            if not silent:
                messagebox.showerror("API সংযোগ নেই", "Backend চালু আছে কি না দেখুন।\n\n" + str(e))
            return None

    def label(self, parent, text, size=10, bold=False, fg="#263650"):
        tk.Label(parent, text=text, bg=BG, fg=fg, font=("Segoe UI", size, "bold" if bold else "normal")).pack(
            anchor="w", pady=4
        )

    def _schedule_auto_refresh(self):
        if self._refresh_job:
            self.after_cancel(self._refresh_job)
        self._refresh_job = self.after(10000, self._on_auto_refresh)

    def _on_auto_refresh(self):
        try:
            if self._current_view == "overview":
                self._refresh_overview_silent()
            elif self._current_view == "access_points":
                self._refresh_aps_data(silent=True)
        finally:
            self._schedule_auto_refresh()

    def _refresh_overview_silent(self):
        data = self.request("/dashboard", silent=True)
        aps = self.request("/access-points", silent=True)
        if data is not None and hasattr(self, "_overview_cards"):
            vals = [
                data["hosts"],
                data["access_points"],
                data["active_sessions"],
                f"৳ {data['paid_sales_paisa']/100:,.2f}",
            ]
            for lbl, val in zip(self._overview_cards, vals):
                if lbl.winfo_exists():
                    lbl.config(text=str(val))
        if aps and hasattr(self, "_overview_guest_widgets"):
            self._update_overview_guest_card(aps[0])

    def _update_overview_guest_card(self, ap):
        ssid_lbl, pass_lbl, sync_lbl, state = self._overview_guest_widgets
        if not ssid_lbl.winfo_exists():
            return
        state["ssid"] = ap.get("guest_ssid", "")
        state["password"] = ap.get("guest_password", "")
        ssid_lbl.config(text=state["ssid"] or "—")
        shown_pw = state["password"] if state["visible"] else ("•" * max(8, len(state["password"])))
        pass_lbl.config(text=shown_pw if state["password"] else "(খালি)")
        auto_txt = "চালু (Auto-Sync ON)" if ap.get("auto_sync_enabled") else "বন্ধ (Manual)"
        last_status = ap.get("last_sync_status", "not_configured")
        last_at = ap.get("last_synced_at") or "—"
        sync_lbl.config(text=f"Router Sync: {auto_txt} | Status: {last_status} | Last: {last_at}")

    def _start_local_backend(self):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "8765"],
            cwd=base_dir,
            creationflags=creation_flags,
        )
        self.after(1500, self.refresh_dashboard)

    def refresh_dashboard(self):
        self.clear("Overview", "overview")
        data = self.request("/dashboard", silent=True)
        if data is None:
            card = tk.Frame(self.body, bg="white", highlightbackground="#e1e7f0", highlightthickness=1)
            card.pack(fill="x", pady=12)
            tk.Label(
                card,
                text="Backend API চালু নেই (http://127.0.0.1:8765)",
                bg="white",
                fg="#b91c1c",
                font=("Segoe UI", 13, "bold"),
            ).pack(anchor="w", padx=18, pady=(16, 6))
            tk.Label(
                card,
                text="ডেস্কটপ ড্যাশবোর্ডে ডেটা দেখার জন্য লোকাল Backend সার্ভার চালু থাকা প্রয়োজন। নিচের বাটনে ক্লিক করে এখনই চালু করুন অথবা run_backend.bat চালান।",
                bg="white",
                fg="#475569",
                wraplength=760,
                justify="left",
            ).pack(anchor="w", padx=18, pady=(0, 12))
            btns = tk.Frame(card, bg="white")
            btns.pack(anchor="w", padx=18, pady=(0, 16))
            ttk.Button(btns, text="Start Local Backend & Retry", command=self._start_local_backend).pack(side="left")
            ttk.Button(btns, text="Retry Connection", command=self.refresh_dashboard).pack(side="left", padx=8)
            return
        aps = self.request("/access-points", silent=True) or []
        self.label(self.body, "সিস্টেম সারসংক্ষেপ", 15, True)
        grid = tk.Frame(self.body, bg=BG)
        grid.pack(fill="x", pady=12)
        cards = [
            ("Registered Hosts", data["hosts"]),
            ("Access Points", data["access_points"]),
            ("Active Sessions", data["active_sessions"]),
            ("Verified Sales", f"৳ {data['paid_sales_paisa']/100:,.2f}"),
        ]
        self._overview_cards = []
        for i, (k, v) in enumerate(cards):
            f = tk.Frame(grid, bg="white", highlightbackground="#e1e7f0", highlightthickness=1)
            f.grid(row=0, column=i, sticky="nsew", padx=5)
            tk.Label(f, text=k, bg="white", fg="#78869a", font=("Segoe UI", 9)).pack(anchor="w", padx=14, pady=(14, 4))
            val_lbl = tk.Label(f, text=str(v), bg="white", fg="#17243b", font=("Segoe UI", 20, "bold"))
            val_lbl.pack(anchor="w", padx=14, pady=(0, 14))
            self._overview_cards.append(val_lbl)
            grid.grid_columnconfigure(i, weight=1)

        self.label(self.body, "Guest Network (স্থায়ী তথ্য)", 13, True)
        gcard = tk.Frame(self.body, bg="white", highlightbackground="#e1e7f0", highlightthickness=1)
        gcard.pack(fill="x", pady=(4, 12))
        row1 = tk.Frame(gcard, bg="white")
        row1.pack(fill="x", padx=16, pady=(14, 6))
        tk.Label(row1, text="Guest Network Name:", bg="white", fg="#64748b", font=("Segoe UI", 10)).pack(side="left")
        ssid_lbl = tk.Label(row1, text="—", bg="white", fg="#101d36", font=("Segoe UI", 12, "bold"))
        ssid_lbl.pack(side="left", padx=(8, 24))
        tk.Label(row1, text="Password:", bg="white", fg="#64748b", font=("Segoe UI", 10)).pack(side="left")
        pass_lbl = tk.Label(row1, text="••••••••", bg="white", fg="#101d36", font=("Consolas", 12, "bold"))
        pass_lbl.pack(side="left", padx=8)

        state = {"ssid": "", "password": "", "visible": False}

        def toggle_pw():
            state["visible"] = not state["visible"]
            toggle_btn.config(text="Hide" if state["visible"] else "Show")
            if aps:
                self._update_overview_guest_card({**aps[0], "guest_ssid": state["ssid"], "guest_password": state["password"]})

        def copy_pw():
            if not state["password"]:
                return
            self.clipboard_clear()
            self.clipboard_append(state["password"])
            messagebox.showinfo("Copied", "Guest Password ক্লিপবোর্ডে কপি হয়েছে।")

        toggle_btn = ttk.Button(row1, text="Show", command=toggle_pw)
        toggle_btn.pack(side="left", padx=4)
        ttk.Button(row1, text="Copy", command=copy_pw).pack(side="left", padx=4)
        ttk.Button(row1, text="Configure Sync", command=self.show_aps).pack(side="right")

        sync_lbl = tk.Label(gcard, text="Router Sync: —", bg="white", fg="#475569", font=("Segoe UI", 9))
        sync_lbl.pack(anchor="w", padx=16, pady=(0, 14))
        self._overview_guest_widgets = (ssid_lbl, pass_lbl, sync_lbl, state)
        if aps:
            self._update_overview_guest_card(aps[0])

        self.label(self.body, "গুরুত্বপূর্ণ", 13, True)
        tk.Label(
            self.body,
            text="রাউটার এখনো provision করা না থাকলে বাস্তব Guest Wi-Fi চালু হবে না। পেমেন্ট API webhook যাচাই না হওয়া পর্যন্ত কোনো গেস্টকে ইন্টারনেট দেওয়া হয় না।",
            bg="white",
            fg="#805b22",
            wraplength=780,
            justify="left",
            padx=15,
            pady=15,
        ).pack(fill="x")

    def table(self, title, view_name, path, columns, headers):
        self.clear(title, view_name)
        rows = self.request(path)
        if rows is None:
            return
        tree = ttk.Treeview(self.body, columns=columns, show="headings", height=17)
        for c, h in zip(columns, headers):
            tree.heading(c, text=h)
            tree.column(c, width=140, anchor="w")
        for row in rows:
            tree.insert("", "end", values=[row.get(c, "") for c in columns])
        tree.pack(fill="both", expand=True)

    def show_hosts(self):
        self.table(
            "Hosts",
            "hosts",
            "/hosts",
            ("id", "name", "phone", "location", "status", "commission_rate"),
            ("ID", "Name", "Phone", "Location", "Status", "Commission %"),
        )

    def show_aps(self):
        self.clear("Access Points", "access_points")
        columns = ("id", "host_name", "name", "router_model", "guest_ssid", "router_ip", "auto_sync_enabled", "last_sync_status")
        headers = ("ID", "Host", "Name", "Model", "Guest SSID", "Router IP", "Auto Sync", "Sync Status")
        self.ap_tree = ttk.Treeview(self.body, columns=columns, show="headings", height=7)
        for c, h in zip(columns, headers):
            self.ap_tree.heading(c, text=h)
            self.ap_tree.column(c, width=110, anchor="w")
        self.ap_tree.pack(fill="x")
        self.ap_tree.bind("<<TreeviewSelect>>", self._on_ap_select)

        panel = tk.Frame(self.body, bg="white", highlightbackground="#e1e7f0", highlightthickness=1)
        panel.pack(fill="both", expand=True, pady=(14, 0))
        tk.Label(
            panel,
            text="Guest Network ও Router Auto-Sync সেটিংস",
            bg="white",
            fg="#101d36",
            font=("Segoe UI", 12, "bold"),
        ).pack(anchor="w", padx=16, pady=(12, 6))

        form = tk.Frame(panel, bg="white")
        form.pack(fill="x", padx=16, pady=4)

        self.var_ssid = tk.StringVar()
        self.var_guest_pw = tk.StringVar()
        self.var_router_ip = tk.StringVar()
        self.var_adapter = tk.StringVar(value="cudy_luci")
        self.var_router_user = tk.StringVar(value="admin")
        self.var_router_pw = tk.StringVar()
        self.var_interval = tk.StringVar(value="60")
        self.var_auto_sync = tk.BooleanVar(value=False)
        self._guest_pw_visible = False

        # Row 0: Guest SSID + Guest Password
        tk.Label(form, text="Guest Network Name:", bg="white").grid(row=0, column=0, sticky="w", pady=5)
        ttk.Entry(form, textvariable=self.var_ssid, width=24).grid(row=0, column=1, sticky="w", padx=(8, 18), pady=5)
        tk.Label(form, text="Guest Password:", bg="white").grid(row=0, column=2, sticky="w", pady=5)
        pw_frame = tk.Frame(form, bg="white")
        pw_frame.grid(row=0, column=3, sticky="w", padx=8, pady=5)
        self.guest_pw_entry = ttk.Entry(pw_frame, textvariable=self.var_guest_pw, width=22, show="•")
        self.guest_pw_entry.pack(side="left")

        def toggle_form_pw():
            self._guest_pw_visible = not self._guest_pw_visible
            self.guest_pw_entry.config(show="" if self._guest_pw_visible else "•")
            self.guest_pw_btn.config(text="Hide" if self._guest_pw_visible else "Show")

        self.guest_pw_btn = ttk.Button(pw_frame, text="Show", width=6, command=toggle_form_pw)
        self.guest_pw_btn.pack(side="left", padx=4)

        # Row 1: Router IP + Adapter
        tk.Label(form, text="Router IP / URL:", bg="white").grid(row=1, column=0, sticky="w", pady=5)
        ip_frame = tk.Frame(form, bg="white")
        ip_frame.grid(row=1, column=1, sticky="w", padx=(8, 18), pady=5)
        ttk.Entry(ip_frame, textvariable=self.var_router_ip, width=18).pack(side="left")
        ttk.Button(ip_frame, text="Detect", width=7, command=self._fill_gateway_ip).pack(side="left", padx=4)

        tk.Label(form, text="Router Adapter:", bg="white").grid(row=1, column=2, sticky="w", pady=5)
        ttk.Combobox(
            form,
            textvariable=self.var_adapter,
            values=["cudy_luci", "openwrt_ubus", "manual"],
            state="readonly",
            width=22,
        ).grid(row=1, column=3, sticky="w", padx=8, pady=5)

        # Row 2: Router Username + Router Admin Password
        tk.Label(form, text="Router Username:", bg="white").grid(row=2, column=0, sticky="w", pady=5)
        ttk.Entry(form, textvariable=self.var_router_user, width=24).grid(row=2, column=1, sticky="w", padx=(8, 18), pady=5)
        tk.Label(form, text="Router Admin Password:", bg="white").grid(row=2, column=2, sticky="w", pady=5)
        ttk.Entry(form, textvariable=self.var_router_pw, width=25, show="•").grid(row=2, column=3, sticky="w", padx=8, pady=5)

        # Row 3: Sync Interval + Auto Sync Checkbox
        tk.Label(form, text="Sync Interval (sec):", bg="white").grid(row=3, column=0, sticky="w", pady=5)
        ttk.Entry(form, textvariable=self.var_interval, width=10).grid(row=3, column=1, sticky="w", padx=(8, 18), pady=5)
        tk.Checkbutton(
            form,
            text="রাউটারে পাসওয়ার্ড পরিবর্তন হলে অটো আপডেট চালু রাখুন",
            variable=self.var_auto_sync,
            bg="white",
            activebackground="white",
        ).grid(row=3, column=2, columnspan=2, sticky="w", pady=5)

        self.router_pw_hint = tk.Label(panel, text="", bg="white", fg="#64748b", font=("Segoe UI", 8))
        self.router_pw_hint.pack(anchor="w", padx=16, pady=(2, 6))

        btns = tk.Frame(panel, bg="white")
        btns.pack(fill="x", padx=16, pady=6)
        ttk.Button(btns, text="স্থায়ীভাবে সংরক্ষণ (Save Settings)", command=self._save_ap_settings).pack(side="left")
        ttk.Button(btns, text="এখনই রাউটার থেকে Sync করুন", command=self._sync_ap_now).pack(side="left", padx=10)
        ttk.Button(btns, text="Refresh", command=lambda: self._refresh_aps_data(silent=False)).pack(side="left")

        self.sync_status_label = tk.Label(panel, text="", bg="white", fg="#334155", wraplength=820, justify="left")
        self.sync_status_label.pack(anchor="w", padx=16, pady=(6, 12))

        self._loaded_ap_signature = None
        self._refresh_aps_data(silent=False)

    def _fill_gateway_ip(self):
        gw = detect_gateway_ip()
        if gw:
            self.var_router_ip.set(gw)
        else:
            messagebox.showinfo("Gateway পাওয়া যায়নি", "Default gateway IP স্বয়ংক্রিয়ভাবে পাওয়া যায়নি। রাউটারের IP নিজে লিখুন (যেমন 192.168.10.1)।")

    def _refresh_aps_data(self, silent=False):
        rows = self.request("/access-points", silent=silent)
        if rows is None or not hasattr(self, "ap_tree") or not self.ap_tree.winfo_exists():
            return
        self._ap_cache = rows
        for item in self.ap_tree.get_children():
            self.ap_tree.delete(item)
        for row in rows:
            vals = [
                row.get("id", ""),
                row.get("host_name", ""),
                row.get("name", ""),
                row.get("router_model", ""),
                row.get("guest_ssid", ""),
                row.get("router_ip", "") or "—",
                "ON" if row.get("auto_sync_enabled") else "OFF",
                row.get("last_sync_status", ""),
            ]
            self.ap_tree.insert("", "end", iid=str(row["id"]), values=vals)

        if not rows:
            return
        target_id = self._selected_ap_id if any(r["id"] == self._selected_ap_id for r in rows) else rows[0]["id"]
        self.ap_tree.selection_set(str(target_id))
        ap = next(r for r in rows if r["id"] == target_id)
        self._populate_ap_form(ap, force=(not silent))

    def _on_ap_select(self, _event=None):
        sel = self.ap_tree.selection()
        if not sel:
            return
        ap_id = int(sel[0])
        ap = next((r for r in self._ap_cache if r["id"] == ap_id), None)
        if ap:
            force = ap_id != self._selected_ap_id
            self._populate_ap_form(ap, force=force)

    def _populate_ap_form(self, ap, force=False):
        self._selected_ap_id = ap["id"]
        sig = (ap["id"], ap.get("guest_ssid"), ap.get("guest_password"), ap.get("updated_at"))
        if force or self._loaded_ap_signature != sig:
            self._loaded_ap_signature = sig
            self.var_ssid.set(ap.get("guest_ssid", ""))
            self.var_guest_pw.set(ap.get("guest_password", ""))
            self.var_router_ip.set(ap.get("router_ip", ""))
            self.var_adapter.set(ap.get("router_adapter", "cudy_luci") or "cudy_luci")
            self.var_router_user.set(ap.get("router_username", "admin") or "admin")
            self.var_router_pw.set("")
            self.var_interval.set(str(ap.get("sync_interval_seconds", 60)))
            self.var_auto_sync.set(bool(ap.get("auto_sync_enabled", 0)))

        has_pw = ap.get("has_router_password", False)
        self.router_pw_hint.config(
            text=(
                "Router Admin Password সংরক্ষিত আছে (পরিবর্তন না করলে ফাঁকা রাখুন)।"
                if has_pw
                else "Auto-sync চালু করতে রাউটারের IP ও Router Admin Password দিয়ে Save করুন।"
            )
        )
        err = ap.get("last_sync_error") or ""
        last_at = ap.get("last_synced_at") or "কখনো নয়"
        status = ap.get("last_sync_status", "not_configured")
        msg = f"Sync Status: {status} | Last Synced: {last_at}"
        if err:
            msg += f"\nDetails: {err}"
        self.sync_status_label.config(text=msg, fg="#b91c1c" if status == "error" else "#166534" if "synced" in status else "#475569")

    def _save_ap_settings(self):
        if not self._selected_ap_id:
            messagebox.showwarning("No Access Point", "কোনো Access Point নির্বাচন করা নেই।")
            return
        try:
            interval = max(10, int(self.var_interval.get().strip() or "60"))
        except ValueError:
            messagebox.showwarning("Invalid Interval", "Sync Interval অবশ্যই একটি সংখ্যা হতে হবে (সর্বনিম্ন 10 সেকেন্ড)।")
            return
        payload = {
            "guest_ssid": self.var_ssid.get().strip(),
            "guest_password": self.var_guest_pw.get(),
            "router_ip": self.var_router_ip.get().strip(),
            "router_adapter": self.var_adapter.get(),
            "router_username": self.var_router_user.get().strip() or "admin",
            "router_password": self.var_router_pw.get() or None,
            "auto_sync_enabled": bool(self.var_auto_sync.get()),
            "sync_interval_seconds": interval,
        }
        updated = self.request(f"/access-points/{self._selected_ap_id}/guest-network", method="PUT", json_data=payload)
        if updated is not None:
            self._loaded_ap_signature = None
            self._refresh_aps_data(silent=False)
            messagebox.showinfo("Saved", "Guest Network ও Router Sync সেটিংস স্থায়ীভাবে সংরক্ষিত হয়েছে।")

    def _sync_ap_now(self):
        if not self._selected_ap_id:
            return
        ap_id = self._selected_ap_id
        self.sync_status_label.config(text="রাউটারের সাথে Sync করা হচ্ছে...", fg="#9a6b20")

        def worker():
            res = self.request(f"/access-points/{ap_id}/sync", method="POST", silent=True)
            self.after(0, lambda: self._on_sync_done(res))

        threading.Thread(target=worker, daemon=True).start()

    def _on_sync_done(self, res):
        self._loaded_ap_signature = None
        self._refresh_aps_data(silent=True)
        if res is None:
            messagebox.showerror("Sync ব্যর্থ", "Backend API-এর সাথে যোগাযোগ করা যায়নি।")
            return
        if res.get("ok"):
            if res.get("changed"):
                messagebox.showinfo("Password Updated", f"রাউটার থেকে নতুন পাসওয়ার্ড পাওয়া গেছে এবং সিস্টেমে আপডেট হয়েছে!\nSSID: {res.get('guest_ssid')}")
            else:
                messagebox.showinfo("Synced", f"Sync সম্পন্ন হয়েছে ({res.get('status')})। পাসওয়ার্ড অপরিবর্তিত রয়েছে।")
        else:
            messagebox.showwarning("Sync সম্পূর্ণ হয়নি", res.get("error") or res.get("status") or "Router sync failed.")

    def show_plans(self):
        self.table(
            "Plans",
            "plans",
            "/plans",
            ("id", "name", "price_paisa", "duration_minutes", "speed_mbps", "data_mb", "device_limit"),
            ("ID", "Name", "Price paisa", "Minutes", "Mbps", "Data MB", "Devices"),
        )

    def show_payments(self):
        self.clear("Payments", "payments")
        self.label(self.body, "Payment intents", 14, True)
        self.label(
            self.body,
            "এই সংস্করণে payment intent তৈরি করা যায় API দিয়ে; কিন্তু বিকাশ/নগদ/রকেটের live checkout ও signed webhook adapter এখনো সংযুক্ত নয়।",
            10,
        )

    def show_logs(self):
        self.table(
            "Audit Logs",
            "logs",
            "/audit-logs",
            ("id", "actor", "action", "details", "created_at"),
            ("ID", "Actor", "Action", "Details", "Time"),
        )

    def launch_cudy(self):
        subprocess.Popen([sys.executable, os.path.join(os.path.dirname(__file__), "cudy_wr1200_assistant.py")])


if __name__ == "__main__":
    HotspotDay().mainloop()

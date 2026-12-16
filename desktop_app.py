import base64
import io
import os
import platform
import re
import subprocess
import sys
import threading
import tkinter as tk
import webbrowser
from tkinter import messagebox, ttk

import requests

API = "http://127.0.0.1:8765"
BG, NAVY, BLUE, GREEN = "#f2f5fa", "#0f1f3d", "#2563eb", "#059669"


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


class ShadhinHotspotApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("স্বাধীন হটস্পট (Shadhin Hotspot) | PC Control Center")
        self.geometry("1160x780")
        self.minsize(980, 680)
        self.configure(bg=BG)
        self._current_view = "overview"
        self._refresh_job = None
        self._ap_cache = []
        self._selected_ap_id = None
        self._loaded_ap_signature = None
        self._guest_lang = "bn"
        self._qr_photo_ref = None
        self._build()
        self.refresh_dashboard()
        self._schedule_auto_refresh()

    def _build(self):
        side = tk.Frame(self, bg=NAVY, width=240)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        tk.Label(side, text="◉ স্বাধীন হটস্পট", bg=NAVY, fg="white", font=("Segoe UI", 16, "bold")).pack(
            anchor="w", padx=18, pady=(24, 3)
        )
        tk.Label(side, text="SHADHIN HOTSPOT • PC APP", bg=NAVY, fg="#a8b8d0", font=("Segoe UI", 8)).pack(
            anchor="w", padx=19, pady=(0, 22)
        )
        nav_items = [
            ("Overview (সারসংক্ষেপ)", self.refresh_dashboard),
            ("আমি হটস্পট দিবো (Host)", self.show_host_hub),
            ("আমি হটস্পট নিবো (Guest)", self.show_guest_hub),
            ("Access Points ও Sync", self.show_aps),
            ("Hosts তালিকা", self.show_hosts),
            ("Plans (প্যাকেজ)", self.show_plans),
            ("Audit Logs", self.show_logs),
            ("Cudy WR1200 Setup", self.launch_cudy),
        ]
        for name, fn in nav_items:
            tk.Button(
                side,
                text=name,
                command=fn,
                anchor="w",
                bd=0,
                bg=NAVY,
                fg="white",
                activebackground="#21375f",
                activeforeground="white",
                font=("Segoe UI", 10),
                padx=18,
                pady=11,
            ).pack(fill="x", padx=7, pady=2)

        main = tk.Frame(self, bg=BG)
        main.pack(side="left", fill="both", expand=True)
        head = tk.Frame(main, bg="white", height=66)
        head.pack(fill="x")
        head.pack_propagate(False)
        self.title_label = tk.Label(head, text="Overview", bg="white", fg="#1b2940", font=("Segoe UI", 17, "bold"))
        self.title_label.pack(side="left", padx=25)
        self.api_status = tk.Label(head, text="API checking…", bg="white", fg="#9a6b20", font=("Segoe UI", 9, "bold"))
        self.api_status.pack(side="right", padx=25)
        self.body = tk.Frame(main, bg=BG)
        self.body.pack(fill="both", expand=True, padx=22, pady=18)

    def clear(self, title, view_name):
        self._current_view = view_name
        self.title_label.config(text=title)
        for w in self.body.winfo_children():
            w.destroy()

    def request(self, path, method="GET", json_data=None, silent=False):
        try:
            r = requests.request(method, API + path, json=json_data, timeout=6)
            if not r.ok:
                detail = r.text
                try:
                    detail = r.json().get("detail", detail)
                except Exception:
                    pass
                if not silent:
                    messagebox.showwarning("সতর্কতা", str(detail))
                return None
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

    def _start_local_backend(self):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "8765"],
            cwd=base_dir,
            creationflags=creation_flags,
        )
        self.after(1500, self.refresh_dashboard)

    def _render_offline_card(self):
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
            text="স্বাধীন হটস্পট ডেস্কটপ ড্যাশবোর্ডের জন্য লোকাল Backend সার্ভার চালু থাকা প্রয়োজন। নিচের বাটনে ক্লিক করে এখনই চালু করুন অথবা run_backend.bat চালান।",
            bg="white",
            fg="#475569",
            wraplength=760,
            justify="left",
        ).pack(anchor="w", padx=18, pady=(0, 12))
        btns = tk.Frame(card, bg="white")
        btns.pack(anchor="w", padx=18, pady=(0, 16))
        ttk.Button(btns, text="Start Local Backend & Retry", command=self._start_local_backend).pack(side="left")
        ttk.Button(btns, text="Retry Connection", command=self.refresh_dashboard).pack(side="left", padx=8)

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
        sharing_txt = "ON" if ap.get("sharing_enabled") else "OFF"
        sync_lbl.config(
            text=f"Cudy Status: {ap.get('status')} | Sharing: {sharing_txt} | Sync: {auto_txt} ({ap.get('last_sync_status')})"
        )

    def refresh_dashboard(self):
        self.clear("Overview — স্বাধীন হটস্পট", "overview")
        data = self.request("/dashboard", silent=True)
        if data is None:
            self._render_offline_card()
            return
        aps = self.request("/access-points", silent=True) or []
        self.label(self.body, "সিস্টেম সারসংক্ষেপ (সারা বাংলাদেশ এক ওয়াইফাই জোন)", 14, True)
        grid = tk.Frame(self.body, bg=BG)
        grid.pack(fill="x", pady=10)
        cards = [
            ("Registered Hosts", data["hosts"]),
            ("Cudy / Access Points", data["access_points"]),
            ("Active Sessions", data["active_sessions"]),
            ("Verified Sales", f"৳ {data['paid_sales_paisa']/100:,.2f}"),
        ]
        self._overview_cards = []
        for i, (k, v) in enumerate(cards):
            f = tk.Frame(grid, bg="white", highlightbackground="#e1e7f0", highlightthickness=1)
            f.grid(row=0, column=i, sticky="nsew", padx=5)
            tk.Label(f, text=k, bg="white", fg="#78869a", font=("Segoe UI", 9)).pack(anchor="w", padx=14, pady=(12, 4))
            val_lbl = tk.Label(f, text=str(v), bg="white", fg="#17243b", font=("Segoe UI", 20, "bold"))
            val_lbl.pack(anchor="w", padx=14, pady=(0, 12))
            self._overview_cards.append(val_lbl)
            grid.grid_columnconfigure(i, weight=1)

        self.label(self.body, "Guest Network (স্থায়ী তথ্য — Cudy WR1200)", 13, True)
        gcard = tk.Frame(self.body, bg="white", highlightbackground="#e1e7f0", highlightthickness=1)
        gcard.pack(fill="x", pady=(4, 12))
        row1 = tk.Frame(gcard, bg="white")
        row1.pack(fill="x", padx=16, pady=(14, 6))
        tk.Label(row1, text="Guest Network Name:", bg="white", fg="#64748b", font=("Segoe UI", 10)).pack(side="left")
        ssid_lbl = tk.Label(row1, text="—", bg="white", fg="#101d36", font=("Segoe UI", 12, "bold"))
        ssid_lbl.pack(side="left", padx=(8, 22))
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
            messagebox.showinfo("Copied", "Guest Password ক্লিপবোর্ডে কপি হয়েছে।")

        toggle_btn = ttk.Button(row1, text="Show", command=toggle_pw)
        toggle_btn.pack(side="left", padx=4)
        ttk.Button(row1, text="Copy", command=copy_pw).pack(side="left", padx=4)
        ttk.Button(row1, text="Cudy Auto-Sync", command=self.show_aps).pack(side="right")

        sync_lbl = tk.Label(gcard, text="Router Sync: —", bg="white", fg="#475569", font=("Segoe UI", 9))
        sync_lbl.pack(anchor="w", padx=16, pady=(0, 12))
        self._overview_guest_widgets = (ssid_lbl, pass_lbl, sync_lbl, state)
        if aps:
            self._update_overview_guest_card(aps[0])

        quick = tk.Frame(self.body, bg=BG)
        quick.pack(fill="x", pady=8)
        for title, desc, fn, color in [
            ("আমি হটস্পট দিবো (Host)", "Sharing ON/OFF, Cudy WR1200, সময়সূচি, ৩০% আয় ও সুরক্ষা শিল্ড", self.show_host_hub, NAVY),
            ("আমি হটস্পট নিবো (Guest)", "OTP লগইন, ৩০ মি. ফ্রি ট্রায়াল, প্যাক ক্রয় ও ড্যাশবোর্ড", self.show_guest_hub, BLUE),
            ("Web Captive Portal খুলুন", "ব্রাউজারে স্বাধীন হটস্পট Guest পোর্টাল (/portal)", lambda: webbrowser.open(f"{API}/portal"), GREEN),
        ]:
            c = tk.Frame(quick, bg="white", highlightbackground="#e1e7f0", highlightthickness=1)
            c.pack(side="left", fill="both", expand=True, padx=5)
            tk.Label(c, text=title, bg="white", fg=color, font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=14, pady=(12, 4))
            tk.Label(c, text=desc, bg="white", fg="#64748b", wraplength=240, justify="left", font=("Segoe UI", 9)).pack(
                anchor="w", padx=14, pady=(0, 10)
            )
            ttk.Button(c, text="খুলুন", command=fn).pack(anchor="w", padx=14, pady=(0, 12))

    # -------------------- HOST HUB ("আমি হটস্পট দিবো") --------------------
    def show_host_hub(self):
        self.clear("আমি হটস্পট দিবো — Host & Cudy WR1200 Hub", "host_hub")
        dash = self.request("/host/dashboard?host_id=1", silent=True)
        if dash is None:
            self._render_offline_card()
            return
        aps = dash.get("access_points", [])
        if not aps:
            self.label(self.body, "কোনো Access Point পাওয়া যায়নি।")
            return
        ap = aps[0]
        ap_id = ap["id"]
        earnings = dash["earnings"]

        # Top Sharing Big Switch Banner
        banner = tk.Frame(self.body, bg="white", highlightbackground="#e1e7f0", highlightthickness=1)
        banner.pack(fill="x", pady=(0, 12))
        is_on = bool(ap.get("sharing_enabled"))
        tk.Label(
            banner,
            text=f"হটস্পট শেয়ারিং: {'চালু (ON)' if is_on else 'বন্ধ (OFF)'}  |  Cudy Status: {ap.get('status')} ({ap.get('tunnel_exit_mode')})",
            bg="white",
            fg=GREEN if is_on else "#b91c1c",
            font=("Segoe UI", 12, "bold"),
        ).pack(side="left", padx=16, pady=14)

        def toggle_sharing():
            target = not bool(ap.get("sharing_enabled"))
            res = self.request(f"/access-points/{ap_id}/host-controls", method="PUT", json_data={
                "sharing_enabled": target,
                "schedule_enabled": bool(self.h_sched_on.get()),
                "schedule_start": self.h_sched_start.get().strip(),
                "schedule_end": self.h_sched_end.get().strip(),
                "max_guests": int(self.h_max_guests.get() or 8),
                "guest_speed_mbps": float(self.h_speed.get() or 5),
                "host_priority": bool(self.h_priority.get()),
                "client_isolation": bool(self.h_client_iso.get()),
                "lan_isolation": bool(self.h_lan_iso.get()),
                "new_device_alert": bool(self.h_dev_alert.get()),
                "require_device_approval": bool(self.h_dev_approve.get()),
            })
            if res is not None:
                self.show_host_hub()

        tk.Button(
            banner,
            text=("Sharing বন্ধ করুন (OFF)" if is_on else "Sharing চালু করুন (ON)"),
            command=toggle_sharing,
            bg="#dc2626" if is_on else GREEN,
            fg="white",
            bd=0,
            font=("Segoe UI", 10, "bold"),
            padx=16,
            pady=8,
        ).pack(side="right", padx=16, pady=10)

        nb = ttk.Notebook(self.body)
        nb.pack(fill="both", expand=True)

        tab_ctrl = tk.Frame(nb, bg="white")
        tab_cudy = tk.Frame(nb, bg="white")
        tab_earn = tk.Frame(nb, bg="white")
        tab_sec = tk.Frame(nb, bg="white")
        nb.add(tab_ctrl, text="Sharing, সময়সূচি ও সুরক্ষা")
        nb.add(tab_cudy, text="Cudy WR1200 সংযোগ")
        nb.add(tab_earn, text="আয় (৩০%) ও অতিথি ব্লক")
        nb.add(tab_sec, text="বোনাস: নিজস্ব Wi-Fi ও QR")

        # Tab 1: Controls & Schedule
        self.h_sched_on = tk.BooleanVar(value=bool(ap.get("schedule_enabled")))
        self.h_sched_start = tk.StringVar(value=ap.get("schedule_start", "09:00"))
        self.h_sched_end = tk.StringVar(value=ap.get("schedule_end", "22:00"))
        self.h_max_guests = tk.StringVar(value=str(ap.get("max_guests", 8)))
        self.h_speed = tk.StringVar(value=str(ap.get("guest_speed_mbps", 5)))
        self.h_priority = tk.BooleanVar(value=bool(ap.get("host_priority", 1)))
        self.h_client_iso = tk.BooleanVar(value=bool(ap.get("client_isolation", 1)))
        self.h_lan_iso = tk.BooleanVar(value=bool(ap.get("lan_isolation", 1)))
        self.h_dev_alert = tk.BooleanVar(value=bool(ap.get("new_device_alert", 1)))
        self.h_dev_approve = tk.BooleanVar(value=bool(ap.get("require_device_approval", 0)))

        f1 = tk.Frame(tab_ctrl, bg="white")
        f1.pack(fill="both", expand=True, padx=20, pady=16)
        tk.Checkbutton(f1, text="দোকান/অফিস সময়সূচি অনুযায়ী শেয়ার করুন (যেমন 09:00 - 22:00)", variable=self.h_sched_on, bg="white").grid(row=0, column=0, columnspan=4, sticky="w", pady=4)
        tk.Label(f1, text="শুরু (HH:MM):", bg="white").grid(row=1, column=0, sticky="w", pady=6)
        ttk.Entry(f1, textvariable=self.h_sched_start, width=12).grid(row=1, column=1, sticky="w", padx=8)
        tk.Label(f1, text="শেষ (HH:MM):", bg="white").grid(row=1, column=2, sticky="w", pady=6)
        ttk.Entry(f1, textvariable=self.h_sched_end, width=12).grid(row=1, column=3, sticky="w", padx=8)

        tk.Label(f1, text="সর্বোচ্চ একসাথে Guest:", bg="white").grid(row=2, column=0, sticky="w", pady=6)
        ttk.Entry(f1, textvariable=self.h_max_guests, width=12).grid(row=2, column=1, sticky="w", padx=8)
        tk.Label(f1, text="প্রতি Guest স্পিড (Mbps):", bg="white").grid(row=2, column=2, sticky="w", pady=6)
        ttk.Entry(f1, textvariable=self.h_speed, width=12).grid(row=2, column=3, sticky="w", padx=8)

        tk.Checkbutton(f1, text="নিজের ব্যবহারকে অগ্রাধিকার (Host Priority Mode)", variable=self.h_priority, bg="white").grid(row=3, column=0, columnspan=4, sticky="w", pady=4)
        tk.Checkbutton(f1, text="Client Isolation চালু (গেস্টরা একে অপরের ফোন দেখবে না)", variable=self.h_client_iso, bg="white").grid(row=4, column=0, columnspan=4, sticky="w", pady=4)
        tk.Checkbutton(f1, text="LAN Isolation চালু (PC, প্রিন্টার, CCTV ও রাউটার অ্যাডমিনে প্রবেশ বন্ধ)", variable=self.h_lan_iso, bg="white").grid(row=5, column=0, columnspan=4, sticky="w", pady=4)

        def save_controls():
            res = self.request(f"/access-points/{ap_id}/host-controls", method="PUT", json_data={
                "schedule_enabled": bool(self.h_sched_on.get()),
                "schedule_start": self.h_sched_start.get().strip(),
                "schedule_end": self.h_sched_end.get().strip(),
                "max_guests": int(self.h_max_guests.get() or 8),
                "guest_speed_mbps": float(self.h_speed.get() or 5),
                "host_priority": bool(self.h_priority.get()),
                "client_isolation": bool(self.h_client_iso.get()),
                "lan_isolation": bool(self.h_lan_iso.get()),
                "new_device_alert": bool(self.h_dev_alert.get()),
                "require_device_approval": bool(self.h_dev_approve.get()),
            })
            if res is not None:
                push = res.get("router_push", {})
                note = push.get("note") or ("রাউটারে পুশ হয়েছে" if push.get("pushed") else "ডেটাবেসে সংরক্ষিত")
                messagebox.showinfo("Saved", f"Host নিয়ন্ত্রণ সংরক্ষিত হয়েছে।\nRouter Push: {note}")
                self.show_host_hub()

        ttk.Button(f1, text="নিয়ন্ত্রণ সেভ করুন", command=save_controls).grid(row=6, column=0, sticky="w", pady=14)
        tk.Label(
            f1,
            text="সুরক্ষা নোট: গেস্ট ট্রাফিক স্বাধীন হটস্পট টানেল গেটওয়ের মাধ্যমে আলাদা করার আর্কিটেকচার প্রস্তুত (বাস্তব টানেল সার্ভার সংযুক্তি আলাদা ডিপ্লয়মেন্ট ধাপ)।",
            bg="white",
            fg="#64748b",
            wraplength=760,
            justify="left",
        ).grid(row=7, column=0, columnspan=4, sticky="w", pady=4)

        # Tab 2: Cudy WR1200 Provision & Live Control
        f2 = tk.Frame(tab_cudy, bg="white")
        f2.pack(fill="both", expand=True, padx=20, pady=16)
        tk.Label(
            f2,
            text=f"রাউটার মডেল: {ap.get('router_vendor')} {ap.get('router_model')} | IP: {ap.get('router_ip') or 'সেট করা নেই'} | Adapter: {ap.get('router_adapter')}",
            bg="white",
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor="w", pady=(0, 8))
        tk.Label(
            f2,
            text="নিজস্ব Cudy রাউটার সংযুক্ত করতে আগে 'Access Points ও Sync' ট্যাবে Router IP ও Admin Password সংরক্ষণ করুন, তারপর নিচের বাটন ব্যবহার করুন।",
            bg="white",
            fg="#475569",
            wraplength=760,
            justify="left",
        ).pack(anchor="w", pady=(0, 12))
        cbtns = tk.Frame(f2, bg="white")
        cbtns.pack(anchor="w", pady=6)

        def do_probe():
            res = self.request(f"/access-points/{ap_id}/cudy/probe", method="POST")
            if res:
                messagebox.showinfo("Cudy Probe", f"Host: {res['host']}\nReachable: {res['reachable']}\nOpen Ports: {res['open_ports']}")

        def do_provision(demo):
            res = self.request(f"/access-points/{ap_id}/cudy/provision", method="POST", json_data={"demo_mode": demo})
            if res:
                messagebox.showinfo("Cudy Provision", res.get("message", "Done"))
                self.show_host_hub()

        ttk.Button(cbtns, text="১. Cudy পোর্ট পরীক্ষা (Probe)", command=do_probe).pack(side="left")
        ttk.Button(cbtns, text="২. লাইভ Cudy রাউটার Provision", command=lambda: do_provision(False)).pack(side="left", padx=8)
        ttk.Button(cbtns, text="৩. পিসি Demo Mode চালু করুন", command=lambda: do_provision(True)).pack(side="left", padx=8)
        ttk.Button(cbtns, text="Cudy Compatibility Assistant", command=self.launch_cudy).pack(side="left", padx=8)

        # Tab 3: Earnings (30%) & Anonymous Guest List with Block
        f3 = tk.Frame(tab_earn, bg="white")
        f3.pack(fill="both", expand=True, padx=20, pady=14)
        e_txt = (
            f"মোট বিক্রি: ৳{earnings['gross_sales_paisa']/100:,.2f}   |   "
            f"আপনার ভাগ ({earnings['commission_rate']:.0f}%): ৳{earnings['host_share_paisa']/100:,.2f}   |   "
            f"উত্তোলনযোগ্য: ৳{earnings['available_paisa']/100:,.2f}"
        )
        tk.Label(f3, text=e_txt, bg="#f0fdf4", fg="#166534", font=("Segoe UI", 11, "bold"), padx=12, pady=10).pack(fill="x", pady=(0, 10))

        p_row = tk.Frame(f3, bg="white")
        p_row.pack(fill="x", pady=(0, 10))
        pay_prov = tk.StringVar(value="bkash")
        pay_phone = tk.StringVar(value=dash["host"].get("phone", ""))
        tk.Label(p_row, text="মাসিক Payout মাধ্যম:", bg="white").pack(side="left")
        ttk.Combobox(p_row, textvariable=pay_prov, values=["bkash", "nagad"], state="readonly", width=10).pack(side="left", padx=6)
        ttk.Entry(p_row, textvariable=pay_phone, width=18).pack(side="left", padx=6)

        def req_payout():
            res = self.request("/host/payouts", method="POST", json_data={
                "host_id": 1,
                "provider": pay_prov.get(),
                "account_phone": pay_phone.get().strip(),
            })
            if res:
                messagebox.showinfo("Payout Requested", f"৳{res['amount_paisa']/100:,.2f} উত্তোলনের অনুরোধ রেকর্ড হয়েছে ({pay_prov.get()})।")
                self.show_host_hub()

        ttk.Button(p_row, text="Payout অনুরোধ করুন", command=req_payout).pack(side="left", padx=6)

        tk.Label(f3, text="সক্রিয় গেস্ট (হোস্ট শুধু ছদ্ম নাম দেখেন — নম্বর গোপন থাকে):", bg="white", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(6, 4))
        gtree = ttk.Treeview(f3, columns=("guest_id", "alias", "plan_name", "expires_at", "blocked"), show="headings", height=7)
        for c, h in [("guest_id", "ID"), ("alias", "ছদ্ম নাম"), ("plan_name", "প্ল্যান"), ("expires_at", "মেয়াদ"), ("blocked", "Blocked")]:
            gtree.heading(c, text=h)
            gtree.column(c, width=120, anchor="w")
        for g in dash.get("active_guests", []):
            gtree.insert("", "end", values=[g["guest_id"], g["alias"], g["plan_name"], g["expires_at"], "Yes" if g["blocked"] else "No"])
        gtree.pack(fill="x")

        def block_selected(block_flag):
            sel = gtree.selection()
            if not sel:
                messagebox.showinfo("নির্বাচন করুন", "তালিকা থেকে একটি গেস্ট নির্বাচন করুন।")
                return
            gid = gtree.item(sel[0])["values"][0]
            res = self.request(f"/host/guests/{gid}/block", method="POST", json_data={"blocked": block_flag})
            if res:
                self.show_host_hub()

        gb = tk.Frame(f3, bg="white")
        gb.pack(anchor="w", pady=8)
        ttk.Button(gb, text="১ চাপে Guest ব্লক করুন", command=lambda: block_selected(True)).pack(side="left")
        ttk.Button(gb, text="Unblock করুন", command=lambda: block_selected(False)).pack(side="left", padx=8)

        # Tab 4: Bonus Home Wi-Fi Security & QR
        f4 = tk.Frame(tab_sec, bg="white")
        f4.pack(fill="both", expand=True, padx=20, pady=14)
        left4 = tk.Frame(f4, bg="white")
        left4.pack(side="left", fill="both", expand=True)
        right4 = tk.Frame(f4, bg="#f8fafc", highlightbackground="#e1e7f0", highlightthickness=1, width=250)
        right4.pack(side="right", fill="y", padx=(14, 0))
        right4.pack_propagate(False)

        tk.Checkbutton(left4, text="নতুন ডিভাইস ঢুকলে নোটিফিকেশন দিন", variable=self.h_dev_alert, bg="white").pack(anchor="w")
        tk.Checkbutton(left4, text="অনুমতি ছাড়া নতুন ডিভাইস প্রবেশ বন্ধ রাখুন", variable=self.h_dev_approve, bg="white").pack(anchor="w", pady=(0, 8))

        dtree = ttk.Treeview(left4, columns=("id", "device_name", "mac_address", "ip_address", "status"), show="headings", height=7)
        for c, h in [("id", "ID"), ("device_name", "Device"), ("mac_address", "MAC"), ("ip_address", "IP"), ("status", "Status")]:
            dtree.heading(c, text=h)
            dtree.column(c, width=105, anchor="w")
        for d in dash.get("home_devices", []):
            dtree.insert("", "end", values=[d["id"], d["device_name"], d["mac_address"], d["ip_address"], d["status"]])
        dtree.pack(fill="x", pady=6)

        def dev_action(act):
            sel = dtree.selection()
            if not sel:
                return
            did = dtree.item(sel[0])["values"][0]
            if self.request(f"/host/devices/{did}/action", method="POST", json_data={"action": act}):
                self.show_host_hub()

        def sim_alert():
            res = self.request("/host/devices/simulate-alert", method="POST", json_data={"access_point_id": ap_id})
            if res:
                messagebox.showwarning("নতুন ডিভাইস অ্যালার্ট!", f"অজানা ডিভাইস শনাক্ত হয়েছে:\n{res['device_name']} ({res['mac_address']})")
                self.show_host_hub()

        dbtn = tk.Frame(left4, bg="white")
        dbtn.pack(anchor="w", pady=6)
        ttk.Button(dbtn, text="অনুমোদন (Approve)", command=lambda: dev_action("approved")).pack(side="left")
        ttk.Button(dbtn, text="ব্লক করুন", command=lambda: dev_action("blocked")).pack(side="left", padx=6)
        ttk.Button(dbtn, text="Test Device Alert", command=sim_alert).pack(side="left", padx=6)

        tk.Label(right4, text="নিজস্ব Wi-Fi পাসওয়ার্ড ও QR", bg="#f8fafc", font=("Segoe UI", 10, "bold")).pack(pady=(12, 6))
        priv_ssid = tk.StringVar(value=ap.get("private_ssid") or "Home-Private-WiFi")
        ttk.Entry(right4, textvariable=priv_ssid, width=22).pack(padx=12, pady=4)
        qr_img_lbl = tk.Label(right4, bg="#f8fafc")
        qr_img_lbl.pack(pady=6)
        priv_pw_lbl = tk.Label(right4, text="পাসওয়ার্ড বদলাতে নিচের বাটনে চাপ দিন", bg="#f8fafc", fg="#334155", wraplength=220)
        priv_pw_lbl.pack(padx=10, pady=4)

        def rotate_priv():
            res = self.request(f"/access-points/{ap_id}/private-wifi/rotate", method="POST", json_data={"private_ssid": priv_ssid.get().strip()})
            if not res:
                return
            priv_pw_lbl.config(text=f"SSID: {res['private_ssid']}\nNew Pass: {res['private_password']}")
            b64 = res.get("qr_png_base64")
            if b64:
                try:
                    from PIL import Image, ImageTk

                    img = Image.open(io.BytesIO(base64.b64decode(b64))).resize((160, 160))
                    self._qr_photo_ref = ImageTk.PhotoImage(img)
                    qr_img_lbl.config(image=self._qr_photo_ref)
                except Exception:
                    pass

        ttk.Button(right4, text="১ চাপে নতুন পাসওয়ার্ড + QR", command=rotate_priv).pack(pady=8)

    # -------------------- GUEST HUB ("আমি হটস্পট নিবো") --------------------
    def show_guest_hub(self):
        bn = self._guest_lang == "bn"
        self.clear("আমি হটস্পট নিবো — Guest Portal & Dashboard" if bn else "Guest Portal & Dashboard — Shadhin Hotspot", "guest_hub")
        if self.request("/health", silent=True) is None:
            self._render_offline_card()
            return

        top = tk.Frame(self.body, bg=BG)
        top.pack(fill="x", pady=(0, 8))
        tk.Label(
            top,
            text=("পাসওয়ার্ড ছাড়াই মোবাইল নম্বর ও OTP দিয়ে লগইন" if bn else "Login with Mobile Number & OTP — No shared password needed"),
            bg=BG,
            font=("Segoe UI", 12, "bold"),
        ).pack(side="left")

        def switch_lang():
            self._guest_lang = "en" if self._guest_lang == "bn" else "bn"
            self.show_guest_hub()

        ttk.Button(top, text=("English" if bn else "বাংলা"), command=switch_lang).pack(side="right")
        ttk.Button(top, text="Open Web Portal (/portal)", command=lambda: webbrowser.open(f"{API}/portal")).pack(side="right", padx=8)

        card = tk.Frame(self.body, bg="white", highlightbackground="#e1e7f0", highlightthickness=1)
        card.pack(fill="x", pady=6)
        r1 = tk.Frame(card, bg="white")
        r1.pack(fill="x", padx=16, pady=12)
        self.g_phone = tk.StringVar(value=getattr(self, "_last_guest_phone", "01811223344"))
        self.g_otp = tk.StringVar()
        tk.Label(r1, text=("মোবাইল নম্বর:" if bn else "Mobile:"), bg="white").pack(side="left")
        ttk.Entry(r1, textvariable=self.g_phone, width=18).pack(side="left", padx=8)

        otp_hint = tk.Label(card, text="", bg="white", fg=BLUE, font=("Segoe UI", 9, "bold"))
        otp_hint.pack(anchor="w", padx=16, pady=(0, 6))
        dash_box = tk.Frame(self.body, bg="white", highlightbackground="#e1e7f0", highlightthickness=1)
        dash_box.pack(fill="both", expand=True, pady=(8, 0))
        dash_lbl = tk.Label(dash_box, text=("OTP যাচাই করে আপনার ব্যক্তিগত ড্যাশবোর্ড দেখুন।" if bn else "Verify OTP to view your private dashboard."), bg="white", justify="left", anchor="w")
        dash_lbl.pack(anchor="w", padx=16, pady=12)

        def refresh_guest_dash():
            ph = self.g_phone.get().strip()
            self._last_guest_phone = ph
            d = self.request(f"/guest/dashboard?phone={ph}", silent=True)
            if not d:
                return
            act = d.get("active_session")
            act_txt = (
                f"{act['plan_name']} | বাকি সময়: {act['remaining_minutes']} মি. | বাকি ডেটা: {act['remaining_mb']} MB"
                if act
                else ("কোনো সক্রিয় প্যাক নেই" if bn else "No active pack")
            )
            dash_lbl.config(
                text=(
                    f"Alias: {d['guest']['alias']}   |   ফ্রি ট্রায়াল ব্যবহৃত: {'হ্যাঁ' if d['guest']['trial_used'] else 'না (৩০ মি./২০০ MB ফ্রি available!)'}\n"
                    f"সক্রিয় প্যাক: {act_txt}\n"
                    f"গত ১৪ দিনে ব্যবহার: {d['last_14_days_mb']} MB   |   এই মাসে খরচ: ৳{d['monthly_spend_paisa']/100:,.2f}\n"
                    f"{d['privacy_note']}"
                )
            )

        def send_otp():
            ph = self.g_phone.get().strip()
            res = self.request("/guest/otp/send", method="POST", json_data={"phone": ph, "role": "guest"})
            if res:
                demo = res.get("demo_otp")
                otp_hint.config(text=(f"Demo OTP: {demo} (লাইভ SMS কনফিগার না থাকায় টেস্ট কোড দেখানো হয়েছে)" if demo else res["message"]))

        def verify_otp():
            ph = self.g_phone.get().strip()
            res = self.request("/guest/otp/verify", method="POST", json_data={"phone": ph, "code": self.g_otp.get().strip()})
            if res:
                otp_hint.config(text=f"লগইন সফল: {res['guest']['alias']}", fg=GREEN)
                refresh_guest_dash()

        def claim_trial():
            aps = self.request("/access-points", silent=True) or []
            if not aps:
                return
            res = self.request("/guest/trial/activate", method="POST", json_data={"guest_phone": self.g_phone.get().strip(), "access_point_id": aps[0]["id"]})
            if res:
                messagebox.showinfo("ফ্রি ট্রায়াল চালু", "৩০ মিনিট / ২০০ MB ফ্রি ট্রায়াল চালু হয়েছে!")
                refresh_guest_dash()

        ttk.Button(r1, text=("OTP পাঠান" if bn else "Send OTP"), command=send_otp).pack(side="left", padx=4)
        ttk.Entry(r1, textvariable=self.g_otp, width=10).pack(side="left", padx=6)
        ttk.Button(r1, text=("যাচাই" if bn else "Verify"), command=verify_otp).pack(side="left", padx=4)
        ttk.Button(r1, text=("৩০ মি. ফ্রি ট্রায়াল" if bn else "30m Free Trial"), command=claim_trial).pack(side="left", padx=10)

        # Plans + Payment inside Guest Hub
        plans = self.request("/plans", silent=True) or []
        aps = self.request("/access-points", silent=True) or []
        prow = tk.Frame(dash_box, bg="white")
        prow.pack(fill="x", padx=16, pady=(4, 12))
        pay_method = tk.StringVar(value="bkash")
        tk.Label(prow, text=("পেমেন্ট মাধ্যম:" if bn else "Payment:"), bg="white").pack(side="left")
        ttk.Combobox(prow, textvariable=pay_method, values=["bkash", "nagad", "rocket", "card"], state="readonly", width=10).pack(side="left", padx=8)

        def buy_pack(plan_id):
            if not aps:
                return
            ph = self.g_phone.get().strip()
            intent = self.request("/payments/intents", method="POST", json_data={
                "guest_phone": ph,
                "host_id": aps[0]["host_id"],
                "plan_id": plan_id,
                "provider": pay_method.get(),
            })
            if intent and messagebox.askyesno("Dev Demo Checkout", f"Payment #{intent['payment_id']} তৈরি হয়েছে।\nDev Demo Mode-এ পেমেন্ট verify করে নেট চালু/রিনিউ করবেন?"):
                v = self.request(f"/payments/{intent['payment_id']}/verify-demo", method="POST", json_data={"access_point_id": aps[0]["id"]})
                if v:
                    messagebox.showinfo("নেট চালু!", "প্যাক সক্রিয় হয়েছে (আগের সময় বাকি থাকলে নতুন প্যাকের সাথে যোগ হয়েছে)।")
                    refresh_guest_dash()

        pgrid = tk.Frame(dash_box, bg="white")
        pgrid.pack(fill="x", padx=16, pady=(0, 14))
        for p in plans:
            box = tk.Frame(pgrid, bg="#f8fafc", highlightbackground="#e1e7f0", highlightthickness=1)
            box.pack(side="left", fill="both", expand=True, padx=5)
            tk.Label(box, text=f"{p['name']} — ৳{p['price_paisa']/100:.0f}", bg="#f8fafc", font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=12, pady=(10, 4))
            tk.Label(box, text=f"{p['speed_mbps']} Mbps | {p['data_mb']} MB | {p['device_limit']} Device", bg="#f8fafc", fg="#64748b", font=("Segoe UI", 9)).pack(anchor="w", padx=12, pady=(0, 8))
            ttk.Button(box, text=("কিনুন / Early Renew" if bn else "Buy / Renew"), command=lambda pid=p["id"]: buy_pack(pid)).pack(anchor="w", padx=12, pady=(0, 10))

        refresh_guest_dash()

    # -------------------- ACCESS POINTS & ROUTER SYNC (Existing + Preserved) --------------------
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
        self.clear("Access Points ও Router Auto-Sync", "access_points")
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
            text="Guest Network ও Cudy Router Auto-Sync সেটিংস",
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

        tk.Label(form, text="Router Username:", bg="white").grid(row=2, column=0, sticky="w", pady=5)
        ttk.Entry(form, textvariable=self.var_router_user, width=24).grid(row=2, column=1, sticky="w", padx=(8, 18), pady=5)
        tk.Label(form, text="Router Admin Password:", bg="white").grid(row=2, column=2, sticky="w", pady=5)
        ttk.Entry(form, textvariable=self.var_router_pw, width=25, show="•").grid(row=2, column=3, sticky="w", padx=8, pady=5)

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
            "Plans (স্বচ্ছ প্যাক তালিকা)",
            "plans",
            "/plans",
            ("id", "name", "price_paisa", "duration_minutes", "speed_mbps", "data_mb", "device_limit"),
            ("ID", "Name", "Price paisa", "Minutes", "Mbps", "Data MB", "Devices"),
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
    ShadhinHotspotApp().mainloop()

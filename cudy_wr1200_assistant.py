
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import socket, subprocess, platform, re, json, os
from datetime import datetime
from urllib.parse import urlparse

BG="#f2f5fa"; NAVY="#101d36"; BLUE="#2563eb"

def get_default_gateway():
    try:
        if platform.system().lower()=="windows":
            out=subprocess.check_output(["ipconfig"],text=True,errors="ignore")
            for block in re.split(r"\r?\n\r?\n",out):
                m=re.search(r"Default Gateway[ .]*:\s*([\d.]+)",block,re.I)
                if m and m.group(1)!="0.0.0.0": return m.group(1)
    except Exception:
        pass
    return ""

def tcp_check(host,port,timeout=1.5):
    try:
        with socket.create_connection((host,port),timeout=timeout): return True
    except Exception: return False

class CudyAssistant(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("স্বাধীন হটস্পট | Cudy WR1200 Setup Assistant")
        self.geometry("900x720"); self.minsize(780,620); self.configure(bg=BG)
        self.gateway=tk.StringVar(value=get_default_gateway())
        self.hw=tk.StringVar(value="অজানা")
        self.fw=tk.StringVar()
        self.mode=tk.StringVar(value="Wireless Router")
        self._ui()

    def _ui(self):
        head=tk.Frame(self,bg=NAVY);head.pack(fill="x")
        tk.Label(head,text="স্বাধীন হটস্পট • CUDY WR1200",bg=NAVY,fg="white",font=("Segoe UI",19,"bold")).pack(anchor="w",padx=22,pady=(18,2))
        tk.Label(head,text="Shadhin Hotspot router compatibility & safe setup assistant",bg=NAVY,fg="#bdcbe0",font=("Segoe UI",9)).pack(anchor="w",padx=24,pady=(0,18))
        body=tk.Frame(self,bg=BG);body.pack(fill="both",expand=True,padx=22,pady=16)
        tk.Label(body,text="১. রাউটার শনাক্ত করুন",bg=BG,fg="#17243b",font=("Segoe UI",13,"bold")).pack(anchor="w")
        row=tk.Frame(body,bg=BG);row.pack(fill="x",pady=8)
        tk.Label(row,text="Router/Gateway IP",bg=BG).pack(side="left")
        ttk.Entry(row,textvariable=self.gateway,width=22).pack(side="left",padx=8)
        ttk.Button(row,text="লোকাল রাউটার পরীক্ষা",command=self.probe).pack(side="left")
        self.probe_result=tk.Label(body,text="পরীক্ষা করা হয়নি",bg=BG,fg="#7b8798")
        self.probe_result.pack(anchor="w",pady=(0,10))
        tk.Label(body,text="২. হার্ডওয়্যার ও ফার্মওয়্যার",bg=BG,fg="#17243b",font=("Segoe UI",13,"bold")).pack(anchor="w",pady=(8,4))
        form=tk.Frame(body,bg="white",highlightbackground="#e1e7f0",highlightthickness=1);form.pack(fill="x")
        for label,var,values in [("Hardware Version",self.hw,["অজানা","V1.0","V2.0","V2.1","V3.0","অন্যান্য"]),
                                 ("Operating Mode",self.mode,["Wireless Router","Access Point"])]:
            r=tk.Frame(form,bg="white");r.pack(fill="x",padx=14,pady=8)
            tk.Label(r,text=label,bg="white",width=20,anchor="w").pack(side="left")
            ttk.Combobox(r,textvariable=var,values=values,state="readonly",width=24).pack(side="left")
        r=tk.Frame(form,bg="white");r.pack(fill="x",padx=14,pady=8)
        tk.Label(r,text="Firmware Version",bg="white",width=20,anchor="w").pack(side="left")
        ttk.Entry(r,textvariable=self.fw,width=28).pack(side="left")
        tk.Label(body,text="৩. নিরাপদ কনফিগারেশন চেকলিস্ট",bg=BG,fg="#17243b",font=("Segoe UI",13,"bold")).pack(anchor="w",pady=(14,5))
        self.checks=[]
        checklist=[
            "রাউটারের কনফিগারেশন ব্যাকআপ নেওয়া হয়েছে",
            "Private Wi-Fi অক্ষত রাখা হয়েছে",
            "Guest Network আলাদা SSID হিসেবে তৈরি করা হয়েছে",
            "Guest Network-এর Access Filter / LAN access সীমাবদ্ধতা যাচাই করা হয়েছে",
            "Wireless Client Isolation / Separate Client চালু ও পরীক্ষা করা হয়েছে",
            "Guest থেকে router admin page, PC, printer ও CCTV-তে প্রবেশ বন্ধ—পরীক্ষিত",
            "Guest traffic quota / speed limit ও session accounting বাস্তবে যাচাই করা হয়েছে",
            "WAN internet, reboot ও power recovery পরীক্ষা করা হয়েছে"
        ]
        for item in checklist:
            v=tk.BooleanVar()
            cb=tk.Checkbutton(body,text=item,variable=v,bg=BG,activebackground=BG,anchor="w",justify="left",wraplength=810)
            cb.pack(fill="x",anchor="w",pady=2)
            self.checks.append((item,v))
        bottom=tk.Frame(body,bg=BG);bottom.pack(fill="x",pady=12)
        ttk.Button(bottom,text="Compatibility Report সংরক্ষণ",command=self.save_report).pack(side="left")
        ttk.Button(bottom,text="Cudy অফিসিয়াল গাইড খুলুন",command=self.open_docs).pack(side="left",padx=8)
        tk.Label(body,text="সতর্কতা: এই সহায়ক শুধু লোকাল IP/পোর্ট পরীক্ষা ও সেটআপ চেকলিস্ট তৈরি করে। এটি রাউটারে লগইন করে না, কনফিগারেশন বদলায় না, Firmware ফ্ল্যাশ করে না।",bg=BG,fg="#9a641c",wraplength=820,justify="left",font=("Segoe UI",9,"bold")).pack(anchor="w",pady=(4,0))

    def probe(self):
        host=self.gateway.get().strip()
        if not host:
            messagebox.showwarning("IP দরকার","রাউটারের LAN/Gateway IP লিখুন।");return
        results={p:tcp_check(host,p) for p in (80,443,8080,8443)}
        open_ports=[str(p) for p,ok in results.items() if ok]
        self.probe_result.config(text=("Reachable: "+host+" | TCP ports open: "+(", ".join(open_ports) if open_ports else "কোনো পরিচিত web port সাড়া দেয়নি")),fg="#16865b" if open_ports else "#b36b1b")

    def save_report(self):
        report={
            "product":"Cudy WR1200",
            "gateway_ip":self.gateway.get().strip(),
            "hardware_version":self.hw.get(),
            "firmware_version":self.fw.get().strip(),
            "operating_mode":self.mode.get(),
            "checklist":{name:var.get() for name,var in self.checks},
            "created_at":datetime.now().isoformat(timespec="seconds"),
            "integration_status":"manual_validation_required",
            "note":"No router credentials stored; no router configuration changed."
        }
        path=filedialog.asksaveasfilename(defaultextension=".json",filetypes=[("JSON report","*.json")],initialfile="cudy_wr1200_compatibility_report.json")
        if path:
            with open(path,"w",encoding="utf-8") as f: json.dump(report,f,ensure_ascii=False,indent=2)
            messagebox.showinfo("Saved","Compatibility report সংরক্ষণ হয়েছে।")

    def open_docs(self):
        import webbrowser
        webbrowser.open("https://docs.cudy.com/user_guide/wireless_router/wr1200/")

if __name__=="__main__":
    CudyAssistant().mainloop()

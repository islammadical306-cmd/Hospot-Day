import os
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_PDF = ROOT / "Shadhin_Hotspot_User_Guide_BN.pdf"

BROWSER_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
]

GUIDE_HTML = """<!DOCTYPE html>
<html lang="bn">
<head>
  <meta charset="UTF-8" />
  <title>স্বাধীন হটস্পট — সিস্টেম চালানোর নির্দেশিকা</title>
  <style>
    @page {
      size: A4;
      margin: 14mm 14mm 15mm 14mm;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: "Nirmala UI", "Segoe UI", system-ui, sans-serif;
      color: #17243b;
      font-size: 10.5pt;
      line-height: 1.55;
      background: #ffffff;
    }
    .cover {
      background: linear-gradient(135deg, #0f1f3d 0%, #1d3a6e 100%);
      color: #ffffff;
      padding: 24px 26px;
      border-radius: 12px;
      margin-bottom: 18px;
    }
    .cover .tag {
      display: inline-block;
      background: rgba(255,255,255,0.16);
      padding: 4px 10px;
      border-radius: 999px;
      font-size: 9pt;
      letter-spacing: 0.4px;
      margin-bottom: 8px;
    }
    .cover h1 {
      margin: 4px 0 6px;
      font-size: 22pt;
    }
    .cover p {
      margin: 0;
      color: #dbeafe;
      font-size: 10.5pt;
    }
    .badges {
      margin-top: 12px;
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }
    .badge {
      background: rgba(255,255,255,0.14);
      border: 1px solid rgba(255,255,255,0.25);
      border-radius: 6px;
      padding: 4px 9px;
      font-size: 8.8pt;
    }
    h2 {
      color: #0f1f3d;
      font-size: 13.5pt;
      border-left: 4px solid #2563eb;
      padding-left: 10px;
      margin: 18px 0 10px;
      page-break-after: avoid;
    }
    h3 {
      color: #1e3a8a;
      font-size: 11pt;
      margin: 12px 0 6px;
      page-break-after: avoid;
    }
    .card {
      border: 1px solid #dbe4f0;
      border-radius: 8px;
      padding: 12px 14px;
      margin-bottom: 12px;
      background: #fafcff;
      break-inside: avoid;
    }
    .warn {
      border: 1px solid #f59e0b;
      background: #fffbeb;
      color: #78350f;
      border-radius: 8px;
      padding: 10px 14px;
      margin: 10px 0;
      break-inside: avoid;
    }
    .arch-flow {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      margin: 10px 0;
      break-inside: avoid;
    }
    .node {
      flex: 1;
      border: 1px solid #cbd5e1;
      background: #f8fafc;
      border-radius: 8px;
      padding: 10px 8px;
      text-align: center;
      font-size: 9.2pt;
    }
    .node strong { display: block; color: #0f1f3d; margin-bottom: 3px; }
    .arrow { font-weight: 700; color: #2563eb; font-size: 14pt; }
    table {
      width: 100%;
      border-collapse: collapse;
      margin: 8px 0 14px;
      font-size: 9.5pt;
      break-inside: avoid;
    }
    th, td {
      border: 1px solid #dbe4f0;
      padding: 7px 9px;
      text-align: left;
      vertical-align: top;
    }
    th {
      background: #eff4fb;
      color: #0f1f3d;
      font-weight: 700;
    }
    code {
      font-family: Consolas, monospace;
      background: #eef2f7;
      padding: 1px 5px;
      border-radius: 4px;
      font-size: 9pt;
    }
    ol, ul { margin: 6px 0 8px 18px; padding: 0; }
    li { margin-bottom: 4px; }
    .page-break { page-break-before: always; }
    .footer-note {
      margin-top: 14px;
      font-size: 8.8pt;
      color: #64748b;
      border-top: 1px solid #e2e8f0;
      padding-top: 8px;
      text-align: center;
    }
  </style>
</head>
<body>

  <div class="cover">
    <div class="tag">SHADHIN HOTSPOT • WINDOWS PC USER GUIDE</div>
    <h1>◉ স্বাধীন হটস্পট — সিস্টেম চালানোর নির্দেশিকা</h1>
    <p>সারা বাংলাদেশ এক ওয়াইফাই জোন — পিসি কন্ট্রোল সেন্টার, Cudy WR1200 রাউটার ও ওয়েব ক্যাপটিভ পোর্টাল ব্যবহারের ধাপে ধাপে ম্যানুয়াল</p>
    <div class="badges">
      <span class="badge">PC Desktop App (Tkinter)</span>
      <span class="badge">FastAPI + SQLite Backend</span>
      <span class="badge">Cudy WR1200 Sync &amp; Control</span>
      <span class="badge">Guest SSID: GEST</span>
    </div>
  </div>

  <h2>১. সিস্টেম আর্কিটেকচার ও ফাইল পরিচিতি</h2>
  <div class="arch-flow">
    <div class="node"><strong>গেস্টের ফোন</strong>Wi-Fi (GEST) ও /portal পোর্টালে OTP লগইন</div>
    <div class="arrow">→</div>
    <div class="node"><strong>Cudy WR1200</strong>Guest SSID আলাদা রেখে Client/LAN Isolation</div>
    <div class="arrow">→</div>
    <div class="node"><strong>PC Backend API</strong>FastAPI (127.0.0.1:8765) ও Router Sync Worker</div>
    <div class="arrow">→</div>
    <div class="node"><strong>ডেটাবেস ও UI</strong>hotspot_day.db + পিসি ডেস্কটপ অ্যাপ</div>
  </div>

  <table>
    <thead>
      <tr><th>ফাইল / মডিউল</th><th>কাজ ও ব্যবহার</th></tr>
    </thead>
    <tbody>
      <tr><td><code>run_backend.bat</code></td><td>ভার্চুয়াল এনভায়রনমেন্ট তৈরি, প্যাকেজ ইনস্টল ও API সার্ভার (<code>127.0.0.1:8765</code>) চালু করে।</td></tr>
      <tr><td><code>run_desktop.bat</code></td><td><strong>স্বাধীন হটস্পট PC Control Center</strong> (<code>desktop_app.py</code>) চালু করে।</td></tr>
      <tr><td><code>run_cudy_assistant.bat</code></td><td>Cudy WR1200 পোর্ট পরীক্ষা, হার্ডওয়্যার/ফার্মওয়্যার চেক ও সেফটি চেকলিস্ট তৈরি করে।</td></tr>
      <tr><td><code>backend/main.py</code></td><td>Host, Guest, Cudy Control, Payment Intent, Web Dashboard (<code>/</code>) ও Portal (<code>/portal</code>) API।</td></tr>
      <tr><td><code>backend/router_sync.py</code></td><td>Cudy/OpenWrt রাউটার থেকে পাসওয়ার্ড অটো-সিঙ্ক, পোর্ট প্রোবিং ও Guest স্টেট পুশ করে।</td></tr>
      <tr><td><code>hotspot_day.db</code></td><td>স্থায়ী SQLite ডেটাবেস (Guest SSID: <code>GEST</code>, প্ল্যান, পেমেন্ট, অডিট লগ সংরক্ষিত থাকে)।</td></tr>
    </tbody>
  </table>

  <h2>২. পিসিতে সিস্টেম চালু করার ধাপ (Step-by-Step)</h2>
  <div class="card">
    <ol>
      <li><strong>প্রথমবার প্রস্তুতি:</strong> পিসিতে Python 3.10 বা তার বেশি ভার্সন ইনস্টল রাখুন (<code>python</code>/<code>py</code> PATH-এ থাকতে হবে)।</li>
      <li><strong>ধাপ ১ — Backend চালু করুন:</strong> প্রজেক্ট ফোল্ডারে গিয়ে <code>run_backend.bat</code>-এ ডাবল ক্লিক করুন। সার্ভার <code>http://127.0.0.1:8765</code>-এ চালু হবে।</li>
      <li><strong>ধাপ ২ — Desktop App খুলুন:</strong> এরপর <code>run_desktop.bat</code>-এ ডাবল ক্লিক করুন। <em>(যদি Backend আগে চালু না করে থাকেন, তবে অ্যাপের ভেতরেই <strong>Start Local Backend &amp; Retry</strong> বাটনে ক্লিক করে সার্ভার চালু করতে পারবেন।)</em></li>
      <li><strong>ধাপ ৩ — ওয়েব ড্যাশবোর্ড ও পোর্টাল:</strong> একই পিসি বা লোকাল নেটওয়ার্ক থেকে ব্রাউজারে খুলুন:
        <ul>
          <li>Web Control Center: <code>http://127.0.0.1:8765/</code></li>
          <li>Guest Captive Portal: <code>http://127.0.0.1:8765/portal</code></li>
          <li>API ডকুমেন্টেশন: <code>http://127.0.0.1:8765/docs</code></li>
        </ul>
      </li>
    </ol>
  </div>

  <h2>৩. Cudy WR1200 রাউটার সেটআপ ও পাসওয়ার্ড অটো-সিঙ্ক</h2>
  <div class="card">
    <p style="margin-top:0;">সিস্টেমে আগে থেকেই <code>GEST</code> গেস্ট নেটওয়ার্ক ও তার পাসওয়ার্ড স্থায়ীভাবে সংরক্ষিত আছে (Overview-এর <strong>Show</strong> বাটনে দেখা ও <strong>Copy</strong> করা যায়)। রাউটারে পাসওয়ার্ড বদলালে পিসিতে অটো আপডেট পেতে:</p>
    <ol>
      <li>PC App-এর <strong>Access Points ও Sync</strong> ট্যাবে যান।</li>
      <li><strong>Router IP / URL</strong> ঘরে <code>Detect</code> বাটনে চাপ দিন অথবা রাউটারের IP (যেমন <code>192.168.10.1</code>) লিখুন।</li>
      <li><strong>Router Adapter</strong> বেছে নিন: স্টক Cudy LuCI ওয়েব UI-এর জন্য <code>cudy_luci</code>, অথবা OpenWrt ফার্মওয়্যারের জন্য <code>openwrt_ubus</code>।</li>
      <li>রাউটারের <strong>Router Username</strong> (সাধারণত <code>admin</code>) এবং <strong>Router Admin Password</strong> দিন।</li>
      <li><strong>“রাউটারে পাসওয়ার্ড পরিবর্তন হলে অটো আপডেট চালু রাখুন”</strong> চেকবক্সে টিক দিয়ে <strong>স্থায়ীভাবে সংরক্ষণ (Save Settings)</strong> করুন।</li>
      <li><strong>এখনই রাউটার থেকে Sync করুন</strong> বাটনে ক্লিক করে সংযোগ যাচাই করুন।</li>
    </ol>
  </div>

  <div class="page-break"></div>

  <h2>৪. হোস্ট গাইড (“আমি হটস্পট দিবো”)</h2>
  <table>
    <thead>
      <tr><th>ট্যাব / ফিচার</th><th>কীভাবে ব্যবহার করবেন</th></tr>
    </thead>
    <tbody>
      <tr>
        <td><strong>Sharing ও সময়সূচি</strong></td>
        <td>উপরের বড় <strong>Sharing চালু করুন (ON) / বন্ধ করুন (OFF)</strong> বাটন দিয়ে এক চাপে শেয়ারিং নিয়ন্ত্রণ করুন। চাইলে <code>09:00–22:00</code> সময়সূচি, সর্বোচ্চ গেস্ট সংখ্যা, প্রতি গেস্ট স্পিড (Mbps), <strong>Host Priority</strong>, এবং <strong>Client/LAN Isolation</strong> সেভ করুন।</td>
      </tr>
      <tr>
        <td><strong>Cudy WR1200 সংযোগ</strong></td>
        <td>Sharing ON করার আগে <strong>১. Cudy পোর্ট পরীক্ষা (Probe)</strong> ও <strong>২. লাইভ Cudy রাউটার Provision</strong> চালান। হাতের কাছে লাইভ রাউটার না থাকলে পিসিতে পুরো ফ্লো টেস্ট করতে <strong>৩. পিসি Demo Mode চালু করুন</strong> ব্যবহার করতে পারেন।</td>
      </tr>
      <tr>
        <td><strong>আয় (৩০%) ও অতিথি ব্লক</strong></td>
        <td>মোট বিক্রি, হোস্টের <strong>৩০% শেয়ার</strong> ও উত্তোলনযোগ্য ব্যালেন্স দেখা যায়। bKash/Nagad নম্বর দিয়ে Payout অনুরোধ করা যায়। সক্রিয় অতিথি তালিকায় নম্বর গোপন রেখে শুধু ছদ্মনাম (<code>Guest #...</code>) দেখানো হয়; সমস্যা করলে ১ চাপে <strong>Guest ব্লক</strong> করা যায়।</td>
      </tr>
      <tr>
        <td><strong>নিজস্ব Wi-Fi সুরক্ষা ও QR</strong></td>
        <td>নতুন ডিভাইস ঢুকলে অ্যালার্ট চালু/বন্ধ, ডিভাইস Approve/Block, এবং ডান পাশের প্যানেলে <strong>১ চাপে নতুন পাসওয়ার্ড + QR কোড</strong> তৈরি করে বাসার সবাইকে স্ক্যান করে কানেক্ট করানো যায়।</td>
      </tr>
    </tbody>
  </table>

  <h2>৫. গেস্ট গাইড (“আমি হটস্পট নিবো”)</h2>
  <div class="card">
    <ol>
      <li>PC App-এর <strong>আমি হটস্পট নিবো (Guest)</strong> ট্যাবে অথবা ব্রাউজারে <code>/portal</code> পেজে যান। প্রয়োজনে উপরের বাটন দিয়ে <strong>বাংলা / English</strong> বদলান।</li>
      <li><strong>OTP লগইন:</strong> নিজের মোবাইল নম্বর দিয়ে <strong>OTP পাঠান</strong> ক্লিক করুন এবং কোড বসিয়ে <strong>যাচাই / লগইন</strong> করুন।</li>
      <li><strong>ফ্রি ট্রায়াল:</strong> নতুন নম্বরের জন্য <strong>৩০ মিনিট / ২০০ MB ফ্রি ট্রায়াল</strong> বাটনে চাপ দিয়ে আগে স্পিড পরীক্ষা করুন (প্রতি নম্বরে একবার)।</li>
      <li><strong>প্যাক ক্রয় ও Early Renewal:</strong> <code>১ ঘণ্টা (৳১০)</code>, <code>১ দিন (৳৩০)</code> বা <code>৭ দিন (৳১৫০)</code> বেছে নিয়ে bKash / Nagad / Rocket / Card নির্বাচন করুন। আগের প্যাক চালু থাকা অবস্থায় রিনিউ করলে বাকি মিনিট নষ্ট না হয়ে নতুন সময়ের সাথে যোগ হয়ে যায়।</li>
      <li><strong>ব্যক্তিগত ড্যাশবোর্ড:</strong> লগইনের পর বাকি সময়, বাকি MB, গত ১৪ দিনের ব্যবহার ও এই মাসের খরচ শুধু গেস্ট নিজেই দেখতে পারেন।</li>
    </ol>
  </div>

  <h2>৬. Render ক্লাউড ডিপ্লয়মেন্ট ও সমস্যা সমাধান</h2>
  <table>
    <thead>
      <tr><th>বিষয় / সমস্যা</th><th>সমাধান ও করণীয়</th></tr>
    </thead>
    <tbody>
      <tr>
        <td><strong>Render Start Command</strong></td>
        <td>Build: <code>pip install -r requirements.txt</code> এবং Start: <code>uvicorn backend.main:app --host 0.0.0.0 --port $PORT</code> (অথবা <code>python main.py</code>)।</td>
      </tr>
      <tr>
        <td><strong>ক্লাউড vs লোকাল রাউটার</strong></td>
        <td>Render ক্লাউড সার্ভার সরাসরি বাসার <code>192.168.x.x</code> রাউটারে ঢুকতে পারে না। লোকাল রাউটার সিঙ্কের জন্য পিসি অ্যাপ চালান অথবা লোকাল স্ক্রিপ্ট থেকে <code>POST /access-points/{id}/sync-webhook</code>-এ <code>ROUTER_SYNC_WEBHOOK_TOKEN</code> সহ আপডেট পাঠান।</td>
      </tr>
      <tr>
        <td><strong>API সংযোগ নেই / খালি স্ক্রিন</strong></td>
        <td><code>run_backend.bat</code> চালু আছে কি না দেখুন অথবা Desktop App-এর <strong>Start Local Backend &amp; Retry</strong> বাটনে ক্লিক করুন।</td>
      </tr>
      <tr>
        <td><strong>Cudy Sync Error</strong></td>
        <td>Router IP সঠিক কি না, রাউটার একই নেটওয়ার্কে আছে কি না এবং Admin Password সঠিক কি না যাচাই করুন।</td>
      </tr>
    </tbody>
  </table>

  <div class="warn">
    <strong>প্রোডাকশন নোট:</strong> পিসি অ্যাপে OTP ও পেমেন্ট ভেরিফিকেশন বর্তমানে ডেভেলপমেন্ট/ডেমো মোড সমর্থন করে। বাস্তব বাণিজ্যিক ব্যবহারের আগে লাইভ SMS গেটওয়ে API, bKash/Nagad/Rocket signed webhook, বাহ্যিক টানেল/RADIUS সার্ভার ও HTTPS কনফিগারেশন বাধ্যতামূলক।
  </div>

  <div class="footer-note">
    স্বাধীন হটস্পট (Shadhin Hotspot) • Windows PC Edition • Generated from workspace documentation
  </div>
</body>
</html>
"""


def find_browser() -> str:
    for path in BROWSER_CANDIDATES:
        if os.path.exists(path):
            return path
    raise FileNotFoundError("Microsoft Edge or Google Chrome not found for PDF rendering.")


def generate_pdf(output_path: Path = OUT_PDF) -> Path:
    browser = find_browser()
    with tempfile.NamedTemporaryFile("w", suffix=".html", encoding="utf-8", delete=False) as tmp:
        tmp.write(GUIDE_HTML)
        html_path = Path(tmp.name)

    try:
        cmd = [
            browser,
            "--headless",
            "--disable-gpu",
            "--no-pdf-header-footer",
            f"--print-to-pdf={str(output_path)}",
            html_path.as_uri(),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if res.returncode != 0 or not output_path.exists():
            raise RuntimeError(f"PDF generation failed: {res.stderr or res.stdout}")
        return output_path
    finally:
        if html_path.exists():
            html_path.unlink()


if __name__ == "__main__":
    out = generate_pdf()
    print(f"Generated PDF: {out} ({out.stat().st_size} bytes)")

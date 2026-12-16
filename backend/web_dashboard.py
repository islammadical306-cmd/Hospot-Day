DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="bn">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>স্বাধীন হটস্পট | Web Control Center</title>
  <style>
    :root {
      --bg: #f2f5fa;
      --navy: #0f1f3d;
      --navy-hover: #21375f;
      --blue: #2563eb;
      --emerald: #059669;
      --card: #ffffff;
      --border: #e1e7f0;
      --text: #17243b;
      --muted: #64748b;
      --green: #16865b;
      --red: #b91c1c;
      --amber: #9a6b20;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: "Segoe UI", system-ui, -apple-system, sans-serif;
      background: var(--bg);
      color: var(--text);
      display: flex;
      min-height: 100vh;
    }
    .sidebar {
      width: 240px;
      background: var(--navy);
      color: #fff;
      padding: 24px 12px;
      flex-shrink: 0;
      display: flex;
      flex-direction: column;
      gap: 6px;
    }
    .brand { font-size: 19px; font-weight: 700; padding: 0 12px; }
    .subbrand { font-size: 11px; color: #a8b8d0; letter-spacing: 0.5px; padding: 0 12px 18px; }
    .nav-btn {
      background: transparent;
      border: 0;
      color: #fff;
      text-align: left;
      padding: 11px 14px;
      border-radius: 8px;
      cursor: pointer;
      font-size: 14px;
      text-decoration: none;
      display: block;
    }
    .nav-btn:hover, .nav-btn.active { background: var(--navy-hover); }
    .main { flex: 1; display: flex; flex-direction: column; min-width: 0; }
    .topbar {
      background: #fff;
      border-bottom: 1px solid var(--border);
      padding: 16px 24px;
      display: flex;
      align-items: center;
      justify-content: space-between;
    }
    .topbar h1 { margin: 0; font-size: 20px; }
    .status-pill { font-size: 13px; font-weight: 600; color: var(--green); }
    .content { padding: 22px 24px; max-width: 1120px; width: 100%; }
    .grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
      gap: 14px;
      margin-bottom: 18px;
    }
    .card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 16px 18px;
      margin-bottom: 16px;
    }
    .stat-label { font-size: 12px; color: var(--muted); margin-bottom: 6px; }
    .stat-value { font-size: 26px; font-weight: 700; color: var(--text); }
    .row { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; }
    .mono { font-family: Consolas, monospace; font-weight: 700; font-size: 16px; }
    .btn {
      border: 1px solid var(--border);
      background: #fff;
      color: var(--text);
      padding: 7px 13px;
      border-radius: 6px;
      cursor: pointer;
      font-size: 13px;
      font-weight: 600;
      text-decoration: none;
    }
    .btn.primary { background: var(--blue); border-color: var(--blue); color: #fff; }
    .btn.green { background: var(--emerald); border-color: var(--emerald); color: #fff; }
    .btn:hover { opacity: 0.92; }
    .form-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(230px, 1fr));
      gap: 12px;
      margin-top: 10px;
    }
    label { display: block; font-size: 12px; color: var(--muted); margin-bottom: 4px; }
    input[type="text"], input[type="password"], input[type="number"], select {
      width: 100%;
      padding: 8px 10px;
      border: 1px solid #cbd5e1;
      border-radius: 6px;
      font-size: 14px;
    }
    table { width: 100%; border-collapse: collapse; font-size: 13px; }
    th, td { text-align: left; padding: 10px 8px; border-bottom: 1px solid var(--border); }
    th { color: var(--muted); font-weight: 600; }
    .muted { color: var(--muted); font-size: 13px; }
    .msg { margin-top: 10px; font-size: 13px; font-weight: 600; }
    .hidden { display: none; }
    @media (max-width: 760px) {
      body { flex-direction: column; }
      .sidebar { width: 100%; flex-direction: row; flex-wrap: wrap; padding: 12px; }
      .subbrand { display: none; }
    }
  </style>
</head>
<body>
  <aside class="sidebar">
    <div class="brand">◉ স্বাধীন হটস্পট</div>
    <div class="subbrand">SHADHIN HOTSPOT CENTER</div>
    <button class="nav-btn active" onclick="showTab('overview', this)">Overview (সারসংক্ষেপ)</button>
    <button class="nav-btn" onclick="showTab('aps', this)">Cudy রাউটার ও Auto-Sync</button>
    <button class="nav-btn" onclick="showTab('hosts', this)">Hosts (হোস্ট তালিকা)</button>
    <button class="nav-btn" onclick="showTab('plans', this)">Plans (প্যাকেজ)</button>
    <button class="nav-btn" onclick="showTab('logs', this)">Audit Logs</button>
    <a class="nav-btn" href="/portal" target="_blank">Guest Portal (/portal) ↗</a>
    <a class="nav-btn" href="/docs" target="_blank">API Docs (/docs) ↗</a>
  </aside>

  <main class="main">
    <header class="topbar">
      <h1 id="pageTitle">Overview — স্বাধীন হটস্পট</h1>
      <span id="apiStatus" class="status-pill">● Connecting…</span>
    </header>

    <div class="content">
      <section id="tab-overview">
        <div class="grid">
          <div class="card"><div class="stat-label">Registered Hosts</div><div id="statHosts" class="stat-value">0</div></div>
          <div class="card"><div class="stat-label">Access Points</div><div id="statAps" class="stat-value">0</div></div>
          <div class="card"><div class="stat-label">Active Sessions</div><div id="statSessions" class="stat-value">0</div></div>
          <div class="card"><div class="stat-label">Verified Sales</div><div id="statSales" class="stat-value">৳ 0.00</div></div>
        </div>

        <div class="card">
          <div class="stat-label">Guest Network (স্থায়ী তথ্য — Cudy WR1200)</div>
          <div class="row" style="margin-top:8px;">
            <span>Guest Network Name: <strong id="ovSsid" class="mono">—</strong></span>
            <span>Password: <strong id="ovPass" class="mono">••••••••</strong></span>
            <button class="btn" id="ovToggleBtn" onclick="toggleOverviewPw()">Show</button>
            <button class="btn" onclick="copyGuestPw()">Copy</button>
            <button class="btn primary" onclick="showTab('aps', document.querySelectorAll('.nav-btn')[1])">Cudy Sync সেটিংস</button>
            <a class="btn green" href="/portal" target="_blank">Guest Captive Portal খুলুন ↗</a>
          </div>
          <div id="ovSyncInfo" class="muted" style="margin-top:10px;">Router Sync: —</div>
        </div>

        <div class="card" style="color:#805b22;">
          সারা দেশ এক ওয়াইফাই জোন — যে নেট দিবে তার জন্য ৩০% আয় ও সম্পূর্ণ প্রাইভেসি/আইসোলেশন শিল্ড, আর যে নেট নিবে তার জন্য ওয়ান-ট্যাপ OTP লগইন ও কম দামে প্যাক। পিসি থেকে পূর্ণ Host/Guest/Cudy নিয়ন্ত্রণ করতে Windows Desktop App ব্যবহার করুন।
        </div>
      </section>

      <section id="tab-aps" class="hidden">
        <div class="card">
          <h3 style="margin-top:0;">Access Points (Cudy WR1200)</h3>
          <div style="overflow-x:auto;">
            <table>
              <thead>
                <tr><th>ID</th><th>Host</th><th>Name</th><th>Model</th><th>Guest SSID</th><th>Router IP</th><th>Sharing</th><th>Auto Sync</th><th>Sync Status</th></tr>
              </thead>
              <tbody id="apsBody"></tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <h3 style="margin-top:0;">Guest Network ও Cudy Router Auto-Sync সেটিংস</h3>
          <div class="form-grid">
            <div><label>Guest Network Name (SSID)</label><input id="fSsid" type="text" /></div>
            <div><label>Guest Password</label><input id="fGuestPw" type="text" /></div>
            <div><label>Router IP / URL</label><input id="fRouterIp" type="text" placeholder="যেমন 192.168.10.1" /></div>
            <div>
              <label>Router Adapter</label>
              <select id="fAdapter">
                <option value="cudy_luci">cudy_luci</option>
                <option value="openwrt_ubus">openwrt_ubus</option>
                <option value="manual">manual</option>
              </select>
            </div>
            <div><label>Router Username</label><input id="fRouterUser" type="text" value="admin" /></div>
            <div><label>Router Admin Password (পরিবর্তন না করলে ফাঁকা রাখুন)</label><input id="fRouterPw" type="password" /></div>
            <div><label>Sync Interval (sec)</label><input id="fInterval" type="number" min="10" max="3600" value="60" /></div>
            <div style="display:flex;align-items:flex-end;gap:8px;padding-bottom:8px;">
              <input id="fAutoSync" type="checkbox" style="width:auto;" />
              <label for="fAutoSync" style="margin:0;color:var(--text);">রাউটারে পাসওয়ার্ড বদলালে অটো আপডেট</label>
            </div>
          </div>
          <div class="row" style="margin-top:14px;">
            <button class="btn primary" onclick="saveApSettings()">স্থায়ীভাবে সংরক্ষণ (Save)</button>
            <button class="btn" onclick="syncApNow()">এখনই রাউটার থেকে Sync করুন</button>
            <button class="btn" onclick="loadAll(true)">Refresh</button>
          </div>
          <div id="apSyncMsg" class="msg muted"></div>
        </div>
      </section>

      <section id="tab-hosts" class="hidden">
        <div class="card" style="overflow-x:auto;">
          <table><thead><tr><th>ID</th><th>Name</th><th>Phone</th><th>Location</th><th>Status</th><th>Commission %</th></tr></thead><tbody id="hostsBody"></tbody></table>
        </div>
      </section>

      <section id="tab-plans" class="hidden">
        <div class="card" style="overflow-x:auto;">
          <table><thead><tr><th>ID</th><th>Name</th><th>Price (paisa)</th><th>Minutes</th><th>Mbps</th><th>Data MB</th><th>Devices</th></tr></thead><tbody id="plansBody"></tbody></table>
        </div>
      </section>

      <section id="tab-logs" class="hidden">
        <div class="card" style="overflow-x:auto;">
          <table><thead><tr><th>ID</th><th>Actor</th><th>Action</th><th>Details</th><th>Time</th></tr></thead><tbody id="logsBody"></tbody></table>
        </div>
      </section>
    </div>
  </main>

  <script>
    let currentTab = 'overview';
    let apCache = [];
    let selectedApId = null;
    let loadedSig = '';
    let ovPwVisible = false;
    let currentGuestPw = '';

    const titles = {
      overview: 'Overview — স্বাধীন হটস্পট',
      aps: 'Cudy রাউটার ও Auto-Sync',
      hosts: 'Hosts (হোস্ট তালিকা)',
      plans: 'Plans (প্যাকেজ)',
      logs: 'Audit Logs'
    };

    function showTab(tab, btn) {
      currentTab = tab;
      document.getElementById('pageTitle').textContent = titles[tab] || 'Dashboard';
      document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
      if (btn) btn.classList.add('active');
      ['overview','aps','hosts','plans','logs'].forEach(t => {
        document.getElementById('tab-' + t).classList.toggle('hidden', t !== tab);
      });
      loadAll(false);
    }

    async function api(path, opts) {
      const res = await fetch(path, opts);
      if (!res.ok) {
        const txt = await res.text();
        throw new Error(txt || ('HTTP ' + res.status));
      }
      return res.json();
    }

    function fillTable(tbodyId, rows, keys) {
      const tb = document.getElementById(tbodyId);
      tb.innerHTML = '';
      rows.forEach(r => {
        const tr = document.createElement('tr');
        keys.forEach(k => {
          const td = document.createElement('td');
          td.textContent = r[k] ?? '';
          tr.appendChild(td);
        });
        tb.appendChild(tr);
      });
    }

    function renderOverviewGuest(ap) {
      if (!ap) return;
      currentGuestPw = ap.guest_password || '';
      document.getElementById('ovSsid').textContent = ap.guest_ssid || '—';
      document.getElementById('ovPass').textContent = ovPwVisible
        ? (currentGuestPw || '(খালি)')
        : (currentGuestPw ? '•'.repeat(Math.max(8, currentGuestPw.length)) : '(খালি)');
      const mode = ap.auto_sync_enabled ? 'চালু (Auto-Sync ON)' : 'বন্ধ (Manual)';
      document.getElementById('ovSyncInfo').textContent =
        `Router Sync: ${mode} | Status: ${ap.last_sync_status || 'not_configured'} | Sharing: ${ap.sharing_enabled ? 'ON' : 'OFF'}`;
    }

    function toggleOverviewPw() {
      ovPwVisible = !ovPwVisible;
      document.getElementById('ovToggleBtn').textContent = ovPwVisible ? 'Hide' : 'Show';
      if (apCache.length) renderOverviewGuest(apCache[0]);
    }

    async function copyGuestPw() {
      if (!currentGuestPw) return;
      await navigator.clipboard.writeText(currentGuestPw);
      alert('Guest Password কপি হয়েছে।');
    }

    function populateApForm(ap, force) {
      selectedApId = ap.id;
      const sig = `${ap.id}|${ap.guest_ssid}|${ap.guest_password}|${ap.updated_at}`;
      if (force || loadedSig !== sig) {
        loadedSig = sig;
        document.getElementById('fSsid').value = ap.guest_ssid || '';
        document.getElementById('fGuestPw').value = ap.guest_password || '';
        document.getElementById('fRouterIp').value = ap.router_ip || '';
        document.getElementById('fAdapter').value = ap.router_adapter || 'cudy_luci';
        document.getElementById('fRouterUser').value = ap.router_username || 'admin';
        document.getElementById('fRouterPw').value = '';
        document.getElementById('fInterval').value = ap.sync_interval_seconds || 60;
        document.getElementById('fAutoSync').checked = !!ap.auto_sync_enabled;
      }
      const msg = document.getElementById('apSyncMsg');
      msg.textContent = `Status: ${ap.last_sync_status || 'not_configured'} | Last Synced: ${ap.last_synced_at || 'কখনো নয়'}${ap.last_sync_error ? ' | Error: ' + ap.last_sync_error : ''}`;
      msg.style.color = ap.last_sync_status === 'error' ? 'var(--red)' : 'var(--muted)';
    }

    async function saveApSettings() {
      if (!selectedApId) return;
      const payload = {
        guest_ssid: document.getElementById('fSsid').value.trim(),
        guest_password: document.getElementById('fGuestPw').value,
        router_ip: document.getElementById('fRouterIp').value.trim(),
        router_adapter: document.getElementById('fAdapter').value,
        router_username: document.getElementById('fRouterUser').value.trim() || 'admin',
        router_password: document.getElementById('fRouterPw').value || null,
        auto_sync_enabled: document.getElementById('fAutoSync').checked,
        sync_interval_seconds: Math.max(10, parseInt(document.getElementById('fInterval').value || '60', 10))
      };
      await api(`/access-points/${selectedApId}/guest-network`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      loadedSig = '';
      await loadAll(true);
      alert('Guest Network ও Router Sync সেটিংস সংরক্ষিত হয়েছে।');
    }

    async function syncApNow() {
      if (!selectedApId) return;
      document.getElementById('apSyncMsg').textContent = 'রাউটারের সাথে Sync করা হচ্ছে...';
      const res = await api(`/access-points/${selectedApId}/sync`, { method: 'POST' });
      loadedSig = '';
      await loadAll(true);
      if (res.ok) {
        alert(res.changed ? `রাউটার থেকে নতুন পাসওয়ার্ড আপডেট হয়েছে: ${res.guest_ssid}` : `Sync সম্পন্ন (${res.status})।`);
      } else {
        alert(res.error || res.status || 'Sync failed');
      }
    }

    async function loadAll(forceForm) {
      try {
        const [dash, aps] = await Promise.all([api('/dashboard'), api('/access-points')]);
        document.getElementById('apiStatus').textContent = '● API Connected';
        document.getElementById('apiStatus').style.color = 'var(--green)';
        document.getElementById('statHosts').textContent = dash.hosts;
        document.getElementById('statAps').textContent = dash.access_points;
        document.getElementById('statSessions').textContent = dash.active_sessions;
        document.getElementById('statSales').textContent = '৳ ' + (dash.paid_sales_paisa / 100).toFixed(2);
        apCache = aps;
        renderOverviewGuest(aps[0]);

        if (currentTab === 'aps') {
          fillTable('apsBody', aps.map(a => ({
            ...a,
            sharing_text: a.sharing_enabled ? 'ON' : 'OFF',
            auto_sync_text: a.auto_sync_enabled ? 'ON' : 'OFF'
          })),
            ['id','host_name','name','router_model','guest_ssid','router_ip','sharing_text','auto_sync_text','last_sync_status']);
          if (aps.length) populateApForm(aps.find(a => a.id === selectedApId) || aps[0], !!forceForm);
        } else if (currentTab === 'hosts') {
          fillTable('hostsBody', await api('/hosts'), ['id','name','phone','location','status','commission_rate']);
        } else if (currentTab === 'plans') {
          fillTable('plansBody', await api('/plans'), ['id','name','price_paisa','duration_minutes','speed_mbps','data_mb','device_limit']);
        } else if (currentTab === 'logs') {
          fillTable('logsBody', await api('/audit-logs'), ['id','actor','action','details','created_at']);
        }
      } catch (err) {
        document.getElementById('apiStatus').textContent = '● API Error';
        document.getElementById('apiStatus').style.color = 'var(--red)';
      }
    }

    loadAll(true);
    setInterval(() => loadAll(false), 10000);
  </script>
</body>
</html>
"""

PORTAL_HTML = """<!DOCTYPE html>
<html lang="bn">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>স্বাধীন হটস্পট | Guest Portal</title>
  <style>
    :root { --bg:#eef3f9; --navy:#0f1f3d; --blue:#2563eb; --green:#059669; --card:#fff; --border:#dce4f0; --muted:#64748b; }
    * { box-sizing:border-box; }
    body { margin:0; font-family:"Segoe UI",system-ui,sans-serif; background:var(--bg); color:#17243b; }
    .head { background:var(--navy); color:#fff; padding:18px 20px; display:flex; justify-content:space-between; align-items:center; }
    .wrap { max-width:760px; margin:20px auto; padding:0 16px; }
    .card { background:var(--card); border:1px solid var(--border); border-radius:12px; padding:18px; margin-bottom:16px; }
    .btn { border:1px solid var(--border); background:#fff; padding:9px 14px; border-radius:8px; cursor:pointer; font-weight:600; }
    .btn.primary { background:var(--blue); border-color:var(--blue); color:#fff; }
    .btn.green { background:var(--green); border-color:var(--green); color:#fff; }
    input, select { width:100%; padding:10px; border:1px solid #cbd5e1; border-radius:8px; font-size:15px; margin-top:6px; }
    .plans { display:grid; grid-template-columns:repeat(auto-fit,minmax(200px,1fr)); gap:12px; }
    .plan-box { border:1px solid var(--border); border-radius:10px; padding:14px; background:#fafcff; }
    .hidden { display:none; }
    .muted { color:var(--muted); font-size:13px; }
  </style>
</head>
<body>
  <header class="head">
    <div>
      <div id="hdrTitle" style="font-size:20px;font-weight:700;">◉ স্বাধীন হটস্পট</div>
      <div id="hdrSub" style="font-size:12px;color:#b8c7e0;">কোনো পাসওয়ার্ড ঝামেলা নয় — নিজের নাম্বারে নিরাপদ ইন্টারনেট</div>
    </div>
    <button class="btn" onclick="toggleLang()" id="langBtn">English</button>
  </header>

  <div class="wrap">
    <div class="card">
      <h3 id="loginTitle" style="margin-top:0;">১. মোবাইল নম্বর ও OTP দিয়ে লগইন</h3>
      <div style="display:flex;gap:10px;flex-wrap:wrap;">
        <input id="phone" type="text" placeholder="017XXXXXXXX" style="flex:1;min-width:190px;" />
        <button class="btn primary" onclick="sendOtp()" id="sendOtpBtn">OTP পাঠান</button>
      </div>
      <div id="otpBox" class="hidden" style="margin-top:10px;">
        <div id="demoOtpHint" class="muted" style="margin-bottom:6px;"></div>
        <div style="display:flex;gap:10px;flex-wrap:wrap;">
          <input id="otpCode" type="text" placeholder="6-digit OTP" style="flex:1;min-width:150px;" />
          <button class="btn green" onclick="verifyOtp()" id="verifyOtpBtn">লগইন করুন</button>
        </div>
      </div>
      <div id="guestStatus" class="muted" style="margin-top:10px;"></div>
    </div>

    <div id="trialCard" class="card hidden">
      <h3 id="trialTitle" style="margin-top:0;">প্রথমবার? ফ্রি ট্রায়াল নিন!</h3>
      <p id="trialDesc" class="muted">৩০ মিনিট ও ২০০ MB একদম ফ্রি — আগে চালিয়ে দেখুন, ভালো লাগলে প্যাক কিনুন।</p>
      <button class="btn green" onclick="activateTrial()" id="trialBtn">ফ্রি ট্রায়াল চালু করুন</button>
    </div>

    <div id="plansCard" class="card">
      <h3 id="plansTitle" style="margin-top:0;">২. স্বচ্ছ প্ল্যান বেছে নিন (সিম প্যাকের চেয়ে সাশ্রয়ী)</h3>
      <div style="margin-bottom:10px;">
        <label class="muted" id="payMethodLbl">পেমেন্ট মাধ্যম:</label>
        <select id="provider">
          <option value="bkash">bKash (বিকাশ)</option>
          <option value="nagad">Nagad (নগদ)</option>
          <option value="rocket">Rocket (রকেট)</option>
          <option value="card">Bank Card (কার্ড)</option>
        </select>
      </div>
      <div id="plansGrid" class="plans"></div>
    </div>

    <div id="dashCard" class="card hidden">
      <h3 id="dashTitle" style="margin-top:0;">আমার ড্যাশবোর্ড (একান্ত ব্যক্তিগত)</h3>
      <div id="dashContent"></div>
    </div>
  </div>

  <script>
    let lang = 'bn';
    let currentPhone = '';
    const text = {
      bn: {
        hdrTitle: '◉ স্বাধীন হটস্পট',
        hdrSub: 'কোনো পাসওয়ার্ড ঝামেলা নয় — নিজের নাম্বারে নিরাপদ ইন্টারনেট',
        langBtn: 'English',
        loginTitle: '১. মোবাইল নম্বর ও OTP দিয়ে লগইন',
        sendOtpBtn: 'OTP পাঠান',
        verifyOtpBtn: 'লগইন করুন',
        trialTitle: 'প্রথমবার? ফ্রি ট্রায়াল নিন!',
        trialDesc: '৩০ মিনিট ও ২০০ MB একদম ফ্রি — আগে চালিয়ে দেখুন, ভালো লাগলে প্যাক কিনুন।',
        trialBtn: 'ফ্রি ট্রায়াল চালু করুন',
        plansTitle: '২. স্বচ্ছ প্ল্যান বেছে নিন (সিম প্যাকের চেয়ে সাশ্রয়ী)',
        payMethodLbl: 'পেমেন্ট মাধ্যম:',
        dashTitle: 'আমার ড্যাশবোর্ড (একান্ত ব্যক্তিগত)',
        buy: 'কিনুন / রিনিউ করুন'
      },
      en: {
        hdrTitle: '◉ Shadhin Hotspot',
        hdrSub: 'No shared wall password — login safely with your own mobile number',
        langBtn: 'বাংলা',
        loginTitle: '1. Login with Mobile Number & OTP',
        sendOtpBtn: 'Send OTP',
        verifyOtpBtn: 'Verify & Login',
        trialTitle: 'First Time? Claim Your Free Trial!',
        trialDesc: '30 minutes & 200 MB free — test speed first, buy a plan when satisfied.',
        trialBtn: 'Activate Free Trial',
        plansTitle: '2. Choose a Transparent Plan',
        payMethodLbl: 'Payment Method:',
        dashTitle: 'My Private Guest Dashboard',
        buy: 'Buy / Early Renew'
      }
    };

    function applyLang() {
      const t = text[lang];
      Object.keys(t).forEach(k => { const el = document.getElementById(k); if (el) el.textContent = t[k]; });
      loadPlans();
    }
    function toggleLang() { lang = lang === 'bn' ? 'en' : 'bn'; applyLang(); }

    async function api(path, opts) {
      const r = await fetch(path, opts);
      const data = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(data.detail || ('HTTP ' + r.status));
      return data;
    }

    async function sendOtp() {
      currentPhone = document.getElementById('phone').value.trim();
      const res = await api('/guest/otp/send', {
        method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({ phone: currentPhone, role:'guest' })
      });
      document.getElementById('otpBox').classList.remove('hidden');
      document.getElementById('demoOtpHint').textContent = res.demo_otp
        ? `Dev Demo OTP: ${res.demo_otp} (লাইভ SMS gateway সংযুক্ত হলে ফোনে যাবে)`
        : res.message;
    }

    async function verifyOtp() {
      const code = document.getElementById('otpCode').value.trim();
      const res = await api('/guest/otp/verify', {
        method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({ phone: currentPhone, code })
      });
      document.getElementById('guestStatus').textContent = `Logged in as ${res.guest.alias} | Client Isolation: Active`;
      document.getElementById('trialCard').classList.toggle('hidden', !!res.guest.trial_used);
      await loadGuestDash();
    }

    async function activateTrial() {
      const aps = await api('/access-points');
      if (!aps.length) return;
      await api('/guest/trial/activate', {
        method:'POST', headers:{'Content-Type':'application/json'},
        body:JSON.stringify({ guest_phone: currentPhone, access_point_id: aps[0].id })
      });
      document.getElementById('trialCard').classList.add('hidden');
      await loadGuestDash();
      alert('৩০ মিনিট / ২০০ MB ফ্রি ট্রায়াল চালু হয়েছে!');
    }

    async function buyPlan(planId) {
      if (!currentPhone) { alert('আগে মোবাইল নম্বর দিয়ে OTP লগইন করুন।'); return; }
      const aps = await api('/access-points');
      const ap = aps[0];
      const provider = document.getElementById('provider').value;
      const intent = await api('/payments/intents', {
        method:'POST', headers:{'Content-Type':'application/json'},
        body:JSON.stringify({ guest_phone: currentPhone, host_id: ap.host_id, plan_id: planId, provider })
      });
      if (confirm(`Payment ID #${intent.payment_id} (${provider}) তৈরি হয়েছে। Dev Demo Mode-এ পেমেন্ট verify করে নেট চালু করবেন?`)) {
        await api(`/payments/${intent.payment_id}/verify-demo`, {
          method:'POST', headers:{'Content-Type':'application/json'},
          body:JSON.stringify({ access_point_id: ap.id })
        });
        await loadGuestDash();
      }
    }

    async function loadPlans() {
      const plans = await api('/plans');
      const grid = document.getElementById('plansGrid');
      grid.innerHTML = '';
      plans.forEach(p => {
        const div = document.createElement('div');
        div.className = 'plan-box';
        const priceTk = (p.price_paisa / 100).toFixed(0);
        const title = document.createElement('div');
        title.style.cssText = 'font-size:17px;font-weight:700;';
        title.textContent = `${p.name} — ৳${priceTk}`;
        const meta = document.createElement('div');
        meta.className = 'muted';
        meta.style.margin = '6px 0';
        meta.textContent = `${p.speed_mbps} Mbps • ${p.data_mb} MB • ${p.device_limit} Device`;
        const btn = document.createElement('button');
        btn.className = 'btn primary';
        btn.textContent = text[lang].buy;
        btn.onclick = () => buyPlan(p.id);
        div.append(title, meta, btn);
        grid.appendChild(div);
      });
    }

    async function loadGuestDash() {
      if (!currentPhone) return;
      const d = await api('/guest/dashboard?phone=' + encodeURIComponent(currentPhone));
      document.getElementById('dashCard').classList.remove('hidden');
      const el = document.getElementById('dashContent');
      el.innerHTML = '';
      const active = d.active_session;
      const p1 = document.createElement('p');
      p1.textContent = `Alias: ${d.guest.alias} | Monthly Spend: ৳${(d.monthly_spend_paisa/100).toFixed(2)} | 14-day Data: ${d.last_14_days_mb} MB`;
      const p2 = document.createElement('p');
      p2.textContent = active
        ? `Active Pack: ${active.plan_name} (Remaining: ${active.remaining_minutes} min, ${active.remaining_mb} MB)`
        : 'Active Pack: কোনো সক্রিয় প্যাক নেই';
      const p3 = document.createElement('p');
      p3.className = 'muted';
      p3.textContent = d.privacy_note;
      el.append(p1, p2, p3);
    }

    applyLang();
  </script>
</body>
</html>
"""

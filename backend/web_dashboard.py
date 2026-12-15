DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="bn">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Hotspot Day | Web Control Center</title>
  <style>
    :root {
      --bg: #f2f5fa;
      --navy: #101d36;
      --navy-hover: #243958;
      --blue: #2563eb;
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
      width: 230px;
      background: var(--navy);
      color: #fff;
      padding: 24px 12px;
      flex-shrink: 0;
      display: flex;
      flex-direction: column;
      gap: 6px;
    }
    .brand { font-size: 19px; font-weight: 700; padding: 0 12px; }
    .subbrand { font-size: 11px; color: #a8b8d0; letter-spacing: 0.6px; padding: 0 12px 18px; }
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
    }
    .btn.primary { background: var(--blue); border-color: var(--blue); color: #fff; }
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
    <div class="brand">◉ HOTSPOT DAY</div>
    <div class="subbrand">WEB CONTROL CENTER</div>
    <button class="nav-btn active" onclick="showTab('overview', this)">Overview</button>
    <button class="nav-btn" onclick="showTab('aps', this)">Access Points &amp; Sync</button>
    <button class="nav-btn" onclick="showTab('hosts', this)">Hosts</button>
    <button class="nav-btn" onclick="showTab('plans', this)">Plans</button>
    <button class="nav-btn" onclick="showTab('logs', this)">Audit Logs</button>
    <a class="nav-btn" href="/docs" target="_blank">API Docs (/docs) ↗</a>
  </aside>

  <main class="main">
    <header class="topbar">
      <h1 id="pageTitle">Overview</h1>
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
          <div class="stat-label">Guest Network (স্থায়ী তথ্য)</div>
          <div class="row" style="margin-top:8px;">
            <span>Guest Network Name: <strong id="ovSsid" class="mono">—</strong></span>
            <span>Password: <strong id="ovPass" class="mono">••••••••</strong></span>
            <button class="btn" id="ovToggleBtn" onclick="toggleOverviewPw()">Show</button>
            <button class="btn" onclick="copyGuestPw()">Copy</button>
            <button class="btn primary" onclick="showTab('aps', document.querySelectorAll('.nav-btn')[1])">Configure Sync</button>
          </div>
          <div id="ovSyncInfo" class="muted" style="margin-top:10px;">Router Sync: —</div>
        </div>

        <div class="card" style="color:#805b22;">
          রাউটার এখনো provision করা না থাকলে বাস্তব Guest Wi-Fi চালু হবে না। পেমেন্ট API webhook যাচাই না হওয়া পর্যন্ত কোনো গেস্টকে ইন্টারনেট দেওয়া হয় না।
        </div>
      </section>

      <section id="tab-aps" class="hidden">
        <div class="card">
          <h3 style="margin-top:0;">Access Points</h3>
          <div style="overflow-x:auto;">
            <table>
              <thead>
                <tr><th>ID</th><th>Host</th><th>Name</th><th>Model</th><th>Guest SSID</th><th>Router IP</th><th>Auto Sync</th><th>Sync Status</th></tr>
              </thead>
              <tbody id="apsBody"></tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <h3 style="margin-top:0;">Guest Network ও Router Auto-Sync সেটিংস</h3>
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
      overview: 'Overview',
      aps: 'Access Points & Router Auto-Sync',
      hosts: 'Hosts',
      plans: 'Plans',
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
        `Router Sync: ${mode} | Status: ${ap.last_sync_status || 'not_configured'} | Last: ${ap.last_synced_at || '—'}`;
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
          fillTable('apsBody', aps.map(a => ({ ...a, auto_sync_text: a.auto_sync_enabled ? 'ON' : 'OFF' })),
            ['id','host_name','name','router_model','guest_ssid','router_ip','auto_sync_text','last_sync_status']);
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

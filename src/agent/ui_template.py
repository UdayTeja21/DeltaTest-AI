"""Single-page HTML/CSS/JS template for the Delta Test AI dynamic dashboard."""

DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Delta Test AI — Unit Test Generator</title>
  <style>
    :root {
      --bg: #090d16;
      --panel: #111827;
      --panel-2: #161f32;
      --panel-3: #1c2740;
      --border: #24314a;
      --text: #e6edf7;
      --muted: #8ea0bd;
      --accent: #4f8cff;
      --accent-2: #7c3aed;
      --passed: #22c55e;
      --passed-bg: rgba(34, 197, 94, 0.14);
      --failed: #ef4444;
      --failed-bg: rgba(239, 68, 68, 0.14);
      --skipped: #f59e0b;
      --skipped-bg: rgba(245, 158, 11, 0.14);
      --error: #fb7185;
      --error-bg: rgba(251, 113, 133, 0.14);
      --repair: #a78bfa;
      --repair-bg: rgba(167, 139, 250, 0.15);
      --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace;
      --sans: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: var(--sans);
      background: var(--bg);
      color: var(--text);
      line-height: 1.45;
    }
    header {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 14px;
      padding: 14px 24px;
      background: var(--panel);
      border-bottom: 1px solid var(--border);
      position: sticky;
      top: 0;
      z-index: 20;
    }
    .brand { display: flex; align-items: center; gap: 12px; }
    .logo {
      width: 36px; height: 36px; border-radius: 10px;
      background: linear-gradient(135deg, var(--accent), var(--accent-2));
      display: grid; place-items: center;
      font-weight: 800; font-size: 17px; color: #fff;
      box-shadow: 0 4px 16px rgba(79, 140, 255, 0.25);
    }
    .brand h1 { margin: 0; font-size: 17px; font-weight: 700; display: flex; align-items: center; gap: 8px; }
    .live-dot {
      width: 8px; height: 8px; border-radius: 50%;
      background: var(--passed);
      box-shadow: 0 0 8px var(--passed);
      display: inline-block;
    }
    .meta-line { font-size: 12px; color: var(--muted); font-family: var(--mono); margin-top: 2px; }
    .controls { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
    input, select, button {
      font-family: inherit; font-size: 13px; border-radius: 8px;
      border: 1px solid var(--border); background: var(--panel-2); color: var(--text);
      padding: 7px 11px;
    }
    input:focus, select:focus { outline: 2px solid var(--accent); border-color: transparent; }
    button { cursor: pointer; font-weight: 600; transition: all 0.15s ease; }
    button:hover:not(:disabled) { background: var(--panel-3); }
    button.primary { background: var(--accent); border-color: var(--accent); color: #fff; }
    button.primary:hover:not(:disabled) { background: #3a79f1; }
    button:disabled { opacity: 0.55; cursor: not-allowed; }

    main { max-width: 1460px; margin: 0 auto; padding: 18px 24px 36px; }

    /* KPIs */
    .kpis {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
      gap: 12px;
      margin-bottom: 16px;
    }
    .kpi {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 13px 16px;
    }
    .kpi .label { font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.05em; }
    .kpi .value { font-size: 24px; font-weight: 700; margin-top: 4px; }
    .kpi.passed .value { color: var(--passed); }
    .kpi.failed .value { color: var(--failed); }
    .kpi.skipped .value { color: var(--skipped); }

    /* Live Job Drawer */
    .live-job {
      background: var(--panel);
      border: 1px solid rgba(79, 140, 255, 0.45);
      border-radius: 12px;
      padding: 16px;
      margin-bottom: 16px;
      box-shadow: 0 8px 24px rgba(0, 0, 0, 0.25);
      display: none;
    }
    .live-job.show { display: block; }
    .live-top {
      display: flex; align-items: center; justify-content: space-between;
      gap: 10px; margin-bottom: 12px;
    }
    .stepper {
      display: grid;
      grid-template-columns: repeat(5, 1fr);
      gap: 8px;
      margin-bottom: 12px;
    }
    @media (max-width: 720px) { .stepper { grid-template-columns: 1fr 1fr; } }
    .step {
      padding: 8px 10px;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: var(--panel-2);
      font-size: 12px;
      color: var(--muted);
      display: flex; align-items: center; gap: 8px;
    }
    .step .dot {
      width: 9px; height: 9px; border-radius: 50%;
      background: var(--border); flex-shrink: 0;
    }
    .step.active {
      border-color: var(--accent);
      color: var(--text);
      background: rgba(79, 140, 255, 0.14);
    }
    .step.active .dot {
      background: var(--accent);
      box-shadow: 0 0 0 4px rgba(79, 140, 255, 0.2);
      animation: pulse 1.2s infinite;
    }
    .step.done { border-color: rgba(34, 197, 94, 0.4); color: var(--passed); }
    .step.done .dot { background: var(--passed); }
    .step.repair-active { border-color: var(--repair); color: var(--repair); }
    .step.repair-active .dot { background: var(--repair); }
    .step.error { border-color: var(--failed); color: var(--failed); }
    .step.error .dot { background: var(--failed); }
    @keyframes pulse {
      0%, 100% { opacity: 1; }
      50% { opacity: 0.4; }
    }
    .live-console {
      background: #070a10;
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 10px 12px;
      font-family: var(--mono);
      font-size: 12px;
      max-height: 170px;
      overflow-y: auto;
    }
    .log-line { display: flex; gap: 10px; margin-bottom: 3px; }
    .log-t { color: var(--muted); min-width: 42px; }
    .log-tag { font-weight: 700; min-width: 72px; }
    .log-tag.DIFF { color: #60a5fa; }
    .log-tag.GEN { color: #c084fc; }
    .log-tag.SANDBOX { color: #fbbf24; }
    .log-tag.RESULT { color: #34d399; }

    /* Main Split Layout */
    .layout {
      display: grid;
      grid-template-columns: 390px 1fr;
      gap: 16px;
      align-items: start;
    }
    @media (max-width: 1024px) { .layout { grid-template-columns: 1fr; } }

    .card {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 10px;
      overflow: hidden;
    }
    .card-header {
      display: flex; align-items: center; justify-content: space-between; gap: 8px;
      padding: 12px 16px;
      border-bottom: 1px solid var(--border);
      background: var(--panel-2);
      font-weight: 600; font-size: 14px;
    }
    .filter-bar {
      display: flex; gap: 8px; padding: 10px 12px;
      border-bottom: 1px solid var(--border);
      background: var(--panel);
    }
    .filter-bar input { flex: 1; min-width: 0; }
    .run-list { max-height: 68vh; overflow-y: auto; }
    .run-item {
      padding: 12px 16px;
      border-bottom: 1px solid var(--border);
      cursor: pointer;
      transition: background 0.12s ease;
    }
    .run-item:hover { background: rgba(79, 140, 255, 0.07); }
    .run-item.active {
      background: rgba(79, 140, 255, 0.14);
      border-left: 3px solid var(--accent);
      padding-left: 13px;
    }
    .run-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 4px; }
    .sha { font-family: var(--mono); font-size: 12px; font-weight: 700; color: #c7d7f5; }
    .badge {
      display: inline-flex; align-items: center; gap: 4px;
      padding: 2px 8px; border-radius: 999px;
      font-size: 11px; font-weight: 700; text-transform: uppercase;
    }
    .badge.passed { color: var(--passed); background: var(--passed-bg); }
    .badge.failed { color: var(--failed); background: var(--failed-bg); }
    .badge.skipped { color: var(--skipped); background: var(--skipped-bg); }
    .badge.error { color: var(--error); background: var(--error-bg); }
    .badge.repair { color: var(--repair); background: var(--repair-bg); }
    .run-msg { font-size: 13px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .run-sub {
      margin-top: 5px; font-size: 11px; color: var(--muted);
      display: flex; justify-content: space-between; gap: 8px;
    }

    /* Detail Pane */
    .detail-body { padding: 16px; }
    .summary-strip {
      display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
      gap: 12px;
      padding: 14px 16px;
      border-radius: 10px;
      background: var(--panel-2);
      border: 1px solid var(--border);
      margin-bottom: 14px;
    }
    .suite-title { font-size: 15px; font-weight: 700; display: flex; align-items: center; gap: 10px; }
    .progress-wrap {
      width: 240px; max-width: 100%;
    }
    .progress-bar {
      height: 8px; border-radius: 999px; background: #0a0f1a;
      border: 1px solid var(--border); overflow: hidden; display: flex;
    }
    .progress-pass { background: var(--passed); height: 100%; }
    .progress-fail { background: var(--failed); height: 100%; }
    .progress-caption { font-size: 11px; color: var(--muted); margin-top: 4px; text-align: right; font-family: var(--mono); }

    .detail-meta {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
      gap: 10px;
      margin-bottom: 14px;
      padding: 12px;
      background: var(--panel-2);
      border-radius: 8px;
      border: 1px solid var(--border);
      font-size: 12px;
    }
    .detail-meta .k { color: var(--muted); display: block; margin-bottom: 2px; font-size: 11px; }
    .detail-meta .v { font-family: var(--mono); word-break: break-all; }

    .file-chips { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 12px; }
    .chip {
      font-family: var(--mono); font-size: 11px; padding: 3px 8px;
      border-radius: 6px; background: var(--panel-2); border: 1px solid var(--border);
    }

    .tabs {
      display: flex; flex-wrap: wrap; gap: 6px;
      border-bottom: 1px solid var(--border);
      margin-bottom: 14px; padding-bottom: 8px;
    }
    .tab-btn { background: transparent; border: 1px solid transparent; color: var(--muted); padding: 6px 12px; }
    .tab-btn.active { background: var(--panel-2); border-color: var(--border); color: var(--text); }

    /* Structured Unit Test Case Table */
    .test-table {
      border: 1px solid var(--border);
      border-radius: 8px;
      overflow: hidden;
      background: #0b101b;
    }
    .test-row {
      display: grid;
      grid-template-columns: 92px 1fr 160px 58px;
      gap: 10px;
      align-items: center;
      padding: 10px 14px;
      border-bottom: 1px solid var(--border);
      font-size: 13px;
    }
    .test-row:last-child { border-bottom: none; }
    .test-row.head {
      background: var(--panel-2);
      font-size: 11px;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--muted);
      font-weight: 700;
    }
    @media (max-width: 720px) {
      .test-row { grid-template-columns: 82px 1fr; }
      .test-row .col-file, .test-row .col-pct { display: none; }
    }
    .test-fn { font-family: var(--mono); font-size: 12.5px; color: var(--text); word-break: break-word; }
    .test-pretty { font-size: 11.5px; color: var(--muted); margin-top: 2px; }
    .col-file { font-family: var(--mono); font-size: 11px; color: var(--muted); text-align: right; }
    .col-pct { font-family: var(--mono); font-size: 11px; color: var(--muted); text-align: right; }

    /* Failure & Warnings Collapsible */
    .failure-box {
      margin-top: 14px;
      border: 1px solid rgba(239, 68, 68, 0.45);
      background: rgba(239, 68, 68, 0.08);
      border-radius: 8px;
      padding: 12px;
    }
    .failure-title { color: var(--failed); font-weight: 700; font-size: 13px; margin-bottom: 8px; }
    details.warn-box {
      margin-top: 12px;
      border: 1px solid var(--border);
      border-radius: 8px;
      background: var(--panel-2);
      padding: 8px 12px;
    }
    details.warn-box summary { cursor: pointer; font-size: 12px; color: var(--skipped); font-weight: 600; }

    /* Syntax Highlighted Code & Diff */
    .code-wrap {
      border: 1px solid var(--border);
      border-radius: 8px;
      background: #080b11;
      overflow: auto;
      max-height: 54vh;
      font-family: var(--mono);
      font-size: 12px;
      line-height: 1.55;
    }
    .code-line { display: flex; padding: 0 12px; }
    .code-line:hover { background: rgba(255, 255, 255, 0.03); }
    .ln {
      user-select: none; color: #4b5c7a; min-width: 38px;
      text-align: right; padding-right: 14px; border-right: 1px solid #1a2233; margin-right: 12px;
    }
    .src { white-space: pre; }
    .tok-kw { color: #c084fc; font-weight: 600; }
    .tok-str { color: #86efac; }
    .tok-com { color: #64748b; font-style: italic; }
    .tok-def { color: #60a5fa; font-weight: 600; }
    .tok-dec { color: #fbbf24; }
    .diff-add { background: rgba(34, 197, 94, 0.14); color: #bbf7d0; }
    .diff-del { background: rgba(239, 68, 68, 0.14); color: #fecaca; }
    .diff-hunk { background: rgba(79, 140, 255, 0.12); color: #93c5fd; font-weight: 600; }

    pre.raw {
      margin: 0; padding: 14px;
      background: #080b11; border: 1px solid var(--border); border-radius: 8px;
      font-family: var(--mono); font-size: 12px; line-height: 1.5;
      overflow: auto; max-height: 48vh; white-space: pre-wrap; word-break: break-word;
    }
    .banner {
      padding: 10px 14px; border-radius: 8px; margin-bottom: 12px;
      font-size: 13px; border: 1px solid var(--border); background: var(--panel-2);
      display: none;
    }
    .banner.show { display: block; }
    .empty { padding: 28px 16px; text-align: center; color: var(--muted); font-size: 13px; }
  </style>
</head>
<body>
  <header>
    <div class="brand">
      <div class="logo">Δ</div>
      <div>
        <h1>Delta Test AI <span class="live-dot" title="Connected"></span></h1>
        <div class="meta-line" id="envMeta">Loading repository info...</div>
      </div>
    </div>
    <div class="controls">
      <select id="recentCommits" title="Recent commits">
        <option value="">Select recent commit...</option>
      </select>
      <input id="shaInput" type="text" placeholder="Commit SHA or HEAD" size="16" />
      <button id="runBtn" class="primary">Generate &amp; Run Tests</button>
      <button id="refreshBtn" title="Refresh runs">Refresh</button>
      <label style="font-size:12px; color:var(--muted); display:flex; align-items:center; gap:5px;">
        <input id="autoRefresh" type="checkbox" checked /> Live (5s)
      </label>
    </div>
  </header>

  <main>
    <div id="statusBanner" class="banner"></div>

    <section id="liveJobBox" class="live-job">
      <div class="live-top">
        <strong id="liveJobTitle">Running pipeline...</strong>
        <span class="meta-line" id="liveJobElapsed">0.0s</span>
      </div>
      <div class="stepper">
        <div class="step" data-step="diff"><span class="dot"></span><span>1. Extract Diff &amp; AST</span></div>
        <div class="step" data-step="gen"><span class="dot"></span><span>2. Generate Pytest</span></div>
        <div class="step" data-step="sandbox"><span class="dot"></span><span>3. Docker Sandbox</span></div>
        <div class="step" data-step="repair"><span class="dot"></span><span>4. Self-Repair (0/1)</span></div>
        <div class="step" data-step="done"><span class="dot"></span><span>5. Verified Report</span></div>
      </div>
      <div class="live-console" id="liveConsole"></div>
    </section>

    <section class="kpis">
      <div class="kpi"><div class="label">Commit Runs</div><div class="value" id="kpiTotal">0</div></div>
      <div class="kpi passed"><div class="label">Suites Passed</div><div class="value" id="kpiPassed">0</div></div>
      <div class="kpi failed"><div class="label">Suites Failed</div><div class="value" id="kpiFailed">0</div></div>
      <div class="kpi skipped"><div class="label">Skipped</div><div class="value" id="kpiSkipped">0</div></div>
      <div class="kpi passed"><div class="label">Unit Tests Passed</div><div class="value" id="kpiTests">0/0</div></div>
      <div class="kpi"><div class="label">Self-Repairs Won</div><div class="value" id="kpiRepaired">0</div></div>
      <div class="kpi"><div class="label">Avg Duration</div><div class="value" id="kpiAvg">0s</div></div>
    </section>

    <section class="layout">
      <div class="card">
        <div class="card-header">
          <span>Run History</span>
          <select id="statusFilter">
            <option value="all">All</option>
            <option value="passed">Passed</option>
            <option value="failed">Failed</option>
            <option value="skipped">Skipped</option>
            <option value="error">Error</option>
          </select>
        </div>
        <div class="filter-bar">
          <input id="searchInput" type="search" placeholder="Filter by SHA or commit message..." />
        </div>
        <div class="run-list" id="runList">
          <div class="empty">Loading runs...</div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <span id="detailTitle">Select a run to inspect</span>
          <div style="display:flex; gap:8px;">
            <button id="copyCodeBtn" style="display:none;">Copy Code</button>
            <button id="downloadCodeBtn" style="display:none;">Download .py</button>
          </div>
        </div>
        <div class="detail-body" id="detailBody">
          <div class="empty">Choose a commit run on the left or click "Generate &amp; Run Tests" above.</div>
        </div>
      </div>
    </section>
  </main>

  <script>
    const state = {
      runs: [],
      selectedRunId: null,
      activeTab: 'tests',
      currentDetail: null,
      diffCache: {},
      activeJobId: null,
      jobPollTimer: null,
    };

    function escapeHtml(str) {
      const div = document.createElement('div');
      div.textContent = str == null ? '' : String(str);
      return div.innerHTML;
    }

    function prettifyTestName(name) {
      return String(name || '')
        .replace(/^test_/, '')
        .replace(/_/g, ' ')
        .trim();
    }

    function highlightPythonLine(line) {
      const trimmed = line.trimStart();
      if (trimmed.startsWith('#')) {
        return `<span class="tok-com">${escapeHtml(line)}</span>`;
      }
      if (trimmed.startsWith('@')) {
        return `<span class="tok-dec">${escapeHtml(line)}</span>`;
      }
      let out = escapeHtml(line);
      out = out.replace(/(&quot;.*?&quot;|&#x27;.*?&#x27;|'.*?')/g, '<span class="tok-str">$1</span>');
      out = out.replace(/\\b(def|class|async|await|import|from|as|return|assert|raise|with|if|elif|else|for|in|try|except|finally|yield|pass|None|True|False)\\b/g,
        '<span class="tok-kw">$1</span>');
      out = out.replace(/(<span class="tok-kw">def<\\/span>\\s+)([A-Za-z_][A-Za-z0-9_]*)/g,
        '$1<span class="tok-def">$2</span>');
      return out;
    }

    function renderHighlightedPython(code) {
      const lines = String(code || '').split('\\n');
      return `<div class="code-wrap">${lines.map((ln, idx) =>
        `<div class="code-line"><span class="ln">${idx + 1}</span><span class="src">${highlightPythonLine(ln)}</span></div>`
      ).join('')}</div>`;
    }

    function renderDiff(diffText) {
      if (!diffText) return '<div class="empty">No diff available for this commit.</div>';
      const lines = diffText.split('\\n');
      return `<div class="code-wrap">${lines.map((ln, idx) => {
        let cls = '';
        if (ln.startsWith('+') && !ln.startsWith('+++')) cls = 'diff-add';
        else if (ln.startsWith('-') && !ln.startsWith('---')) cls = 'diff-del';
        else if (ln.startsWith('@@')) cls = 'diff-hunk';
        return `<div class="code-line ${cls}"><span class="ln">${idx + 1}</span><span class="src">${escapeHtml(ln)}</span></div>`;
      }).join('')}</div>`;
    }

    function showBanner(msg) {
      const el = document.getElementById('statusBanner');
      el.textContent = msg;
      el.classList.add('show');
    }

    function hideBanner() {
      document.getElementById('statusBanner').classList.remove('show');
    }

    async function fetchJson(url, options) {
      const resp = await fetch(url, options);
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      return data;
    }

    async function loadHealthAndCommits() {
      try {
        const health = await fetchJson('/api/health');
        document.getElementById('envMeta').textContent =
          `repo: ${health.repo}  |  model: ${health.model}  |  sandbox: ${health.sandbox_image}`;
      } catch (err) {
        document.getElementById('envMeta').textContent = `Error: ${err.message}`;
      }
      try {
        const data = await fetchJson('/api/commits');
        const sel = document.getElementById('recentCommits');
        sel.innerHTML = '<option value="">Select recent commit...</option>';
        for (const c of data.commits || []) {
          const opt = document.createElement('option');
          opt.value = c.short_sha;
          opt.textContent = `${c.short_sha} — ${c.message.slice(0, 52)}`;
          sel.appendChild(opt);
        }
      } catch (_) {}
    }

    async function loadRuns(preserveSelection = true) {
      try {
        const data = await fetchJson('/api/runs');
        state.runs = data.runs || [];
        const s = data.summary || {};
        document.getElementById('kpiTotal').textContent = s.total ?? 0;
        document.getElementById('kpiPassed').textContent = s.passed ?? 0;
        document.getElementById('kpiFailed').textContent = s.failed ?? 0;
        document.getElementById('kpiSkipped').textContent = s.skipped ?? 0;
        document.getElementById('kpiTests').textContent = `${s.total_unit_passed ?? 0}/${s.total_unit_tests ?? 0}`;
        document.getElementById('kpiRepaired').textContent = `${s.repaired_passed ?? 0}/${s.repaired_total ?? 0}`;
        document.getElementById('kpiAvg').textContent = `${s.avg_duration_seconds ?? 0}s`;

        renderRunList();
        if (state.runs.length > 0) {
          const exists = preserveSelection && state.runs.some(r => r.run_id === state.selectedRunId);
          const targetId = exists ? state.selectedRunId : state.runs[0].run_id;
          if (targetId !== state.selectedRunId || !state.currentDetail) {
            await selectRun(targetId);
          }
        }
      } catch (err) {
        showBanner(`Failed to load runs: ${err.message}`);
      }
    }

    function renderRunList() {
      const filter = document.getElementById('statusFilter').value;
      const q = document.getElementById('searchInput').value.trim().toLowerCase();
      const list = document.getElementById('runList');
      const filtered = state.runs.filter(r => {
        if (filter !== 'all' && r.status !== filter) return false;
        if (q) {
          const hay = `${r.short_sha} ${r.commit_sha} ${r.commit_message}`.toLowerCase();
          if (!hay.includes(q)) return false;
        }
        return true;
      });

      if (filtered.length === 0) {
        list.innerHTML = '<div class="empty">No matching runs found.</div>';
        return;
      }

      list.innerHTML = '';
      for (const r of filtered) {
        const item = document.createElement('div');
        item.className = 'run-item' + (r.run_id === state.selectedRunId ? ' active' : '');
        item.onclick = () => selectRun(r.run_id);

        const pt = r.parsed_tests || {};
        const total = pt.total || 0;
        const passed = (pt.counts && pt.counts.passed) || 0;
        const testsChip = total > 0 ? `${passed}/${total} tests` : '';
        const repairBadge = r.repair_attempted ? '<span class="badge repair">Repaired</span>' : '';

        item.innerHTML = `
          <div class="run-top">
            <span class="sha">${escapeHtml(r.short_sha)}</span>
            <div style="display:flex; gap:6px; align-items:center;">
              ${repairBadge}
              <span class="badge ${escapeHtml(r.status)}">${escapeHtml(r.status)}</span>
            </div>
          </div>
          <div class="run-msg">${escapeHtml(r.commit_message || '(no commit message)')}</div>
          <div class="run-sub">
            <span>${escapeHtml((r.timestamp || '').replace('T', ' ').slice(0, 19))} UTC</span>
            <span>${testsChip ? escapeHtml(testsChip) + ' · ' : ''}${escapeHtml(r.duration_seconds)}s</span>
          </div>
        `;
        list.appendChild(item);
      }
    }

    async function selectRun(runId) {
      state.selectedRunId = runId;
      renderRunList();
      try {
        const detail = await fetchJson(`/api/runs/${encodeURIComponent(runId)}`);
        state.currentDetail = detail;
        renderDetail();
      } catch (err) {
        showBanner(`Failed to load run ${runId}: ${err.message}`);
      }
    }

    async function ensureDiffLoaded(sha) {
      if (state.diffCache[sha]) return state.diffCache[sha];
      try {
        const data = await fetchJson(`/api/commits/${encodeURIComponent(sha)}`);
        state.diffCache[sha] = data;
        return data;
      } catch (err) {
        return { error: err.message };
      }
    }

    function renderTestCasesTab(d) {
      const pt = d.parsed_tests || {};
      const cases = pt.cases || [];
      const counts = pt.counts || {};
      const total = pt.total || 0;
      const passed = counts.passed || 0;
      const failed = (counts.failed || 0) + (counts.error || 0);
      const passPct = total > 0 ? Math.round((passed / total) * 100) : 0;
      const failPct = total > 0 ? Math.round((failed / total) * 100) : 0;

      const summaryHtml = `
        <div class="summary-strip">
          <div>
            <div class="suite-title">
              <span class="badge ${escapeHtml(d.status)}">${escapeHtml(d.status)}</span>
              <span>${total > 0 ? `${passed} / ${total} Unit Tests Passed (${passPct}%)` : 'No pytest cases collected'}</span>
            </div>
            <div style="font-size:12px; color:var(--muted); margin-top:4px;">
              ${pt.pytest_duration ? `Pytest runtime: ${escapeHtml(pt.pytest_duration)} · ` : ''}
              Sandbox total: ${escapeHtml(d.duration_seconds)}s · Attempts: ${escapeHtml(d.attempts)}
              ${d.repair_attempted ? ' · Self-correction applied (1/1)' : ''}
            </div>
          </div>
          <div class="progress-wrap">
            <div class="progress-bar">
              <div class="progress-pass" style="width:${passPct}%"></div>
              <div class="progress-fail" style="width:${failPct}%"></div>
            </div>
            <div class="progress-caption">${passed} passed · ${failed} failed · ${counts.skipped || 0} skipped</div>
          </div>
        </div>
      `;

      let tableHtml = '';
      if (cases.length > 0) {
        tableHtml = `
          <div class="test-table">
            <div class="test-row head">
              <div>Status</div>
              <div>Test Case</div>
              <div class="col-file">Suite File</div>
              <div class="col-pct">Run</div>
            </div>
            ${cases.map(c => `
              <div class="test-row">
                <div><span class="badge ${escapeHtml(c.status)}">${escapeHtml(c.status)}</span></div>
                <div>
                  <div class="test-fn">${escapeHtml(c.name)}</div>
                  <div class="test-pretty">${escapeHtml(prettifyTestName(c.name))}</div>
                </div>
                <div class="col-file">${escapeHtml(c.file)}</div>
                <div class="col-pct">${escapeHtml(c.progress || '-')}</div>
              </div>
            `).join('')}
          </div>
        `;
      } else if (d.status !== 'skipped') {
        tableHtml = `<pre class="raw">${escapeHtml(d.stdout || d.stderr || '(no test cases reported)')}</pre>`;
      }

      const failBlock = pt.failures_block
        ? `<div class="failure-box"><div class="failure-title">Failure / Collection Traceback</div><pre class="raw">${escapeHtml(pt.failures_block)}</pre></div>`
        : '';

      const warnBlock = pt.warnings_count > 0 && pt.warnings_block
        ? `<details class="warn-box"><summary>${pt.warnings_count} pytest warning(s) from target repo (click to expand)</summary><pre class="raw" style="margin-top:8px;">${escapeHtml(pt.warnings_block)}</pre></details>`
        : '';

      return summaryHtml + tableHtml + failBlock + warnBlock;
    }

    async function renderDetail() {
      const d = state.currentDetail;
      if (!d) return;

      document.getElementById('detailTitle').textContent =
        `${d.short_sha} — ${d.commit_message || d.run_id}`;
      const hasCode = Boolean(d.generated_test_code);
      document.getElementById('copyCodeBtn').style.display = hasCode ? 'inline-block' : 'none';
      document.getElementById('downloadCodeBtn').style.display = hasCode ? 'inline-block' : 'none';

      const filesHtml = (d.target_files || []).length
        ? `<div class="file-chips">${d.target_files.map(f => `<span class="chip">${escapeHtml(f)}</span>`).join('')}</div>`
        : '';

      const rationaleHtml = d.rationale
        ? `<p style="margin:0 0 12px; font-size:13px; color:var(--muted);"><strong style="color:var(--text);">Test Rationale:</strong> ${escapeHtml(d.rationale)}</p>`
        : '';

      const extraNote = d.skip_reason || d.error
        ? `<div class="banner show">${escapeHtml(d.skip_reason || d.error)}</div>`
        : '';

      let bodyTabHtml = '';
      if (state.activeTab === 'tests') {
        bodyTabHtml = renderTestCasesTab(d);
      } else if (state.activeTab === 'code') {
        bodyTabHtml = hasCode
          ? renderHighlightedPython(d.generated_test_code)
          : '<div class="empty">No test file generated for this run.</div>';
      } else if (state.activeTab === 'diff') {
        bodyTabHtml = '<div class="empty">Loading commit diff...</div>';
      } else {
        const combined = [d.stdout, d.stderr].filter(Boolean).join('\\n--- STDERR ---\\n');
        bodyTabHtml = `
          <h4 style="margin:0 0 8px; font-size:12px; color:var(--muted);">DOCKER SANDBOX STDOUT / STDERR</h4>
          <pre class="raw" style="margin-bottom:14px;">${escapeHtml(combined || '(empty)')}</pre>
          <h4 style="margin:0 0 8px; font-size:12px; color:var(--muted);">RAW RUN REPORT JSON</h4>
          <pre class="raw">${escapeHtml(JSON.stringify(d, null, 2))}</pre>
        `;
      }

      document.getElementById('detailBody').innerHTML = `
        ${extraNote}
        <div class="detail-meta">
          <div><span class="k">Commit SHA</span><span class="v">${escapeHtml(d.commit_sha)}</span></div>
          <div><span class="k">Generated Suite</span><span class="v">${escapeHtml(d.generated_test_path || '-')}</span></div>
          <div><span class="k">Report JSON</span><span class="v">${escapeHtml(d.report_path || '-')}</span></div>
          <div><span class="k">Exit Code</span><span class="v">${escapeHtml(d.sandbox_exit_code ?? '-')}</span></div>
        </div>
        ${filesHtml}
        ${rationaleHtml}
        <div class="tabs">
          <button class="tab-btn ${state.activeTab === 'tests' ? 'active' : ''}" data-tab="tests">Unit Test Results</button>
          <button class="tab-btn ${state.activeTab === 'code' ? 'active' : ''}" data-tab="code">Generated Tests (.py)</button>
          <button class="tab-btn ${state.activeTab === 'diff' ? 'active' : ''}" data-tab="diff">Commit Diff</button>
          <button class="tab-btn ${state.activeTab === 'raw' ? 'active' : ''}" data-tab="raw">Raw Console &amp; JSON</button>
        </div>
        <div id="tabPanel">${bodyTabHtml}</div>
      `;

      document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.onclick = () => {
          state.activeTab = btn.dataset.tab;
          renderDetail();
        };
      });

      if (state.activeTab === 'diff') {
        const diffData = await ensureDiffLoaded(d.commit_sha);
        const panel = document.getElementById('tabPanel');
        if (panel && state.activeTab === 'diff') {
          if (diffData.error) {
            panel.innerHTML = `<div class="empty">${escapeHtml(diffData.error)}</div>`;
          } else {
            const changed = (diffData.testable_files || []).map(f => `<span class="chip">${escapeHtml(f)}</span>`).join('');
            panel.innerHTML = `<div class="file-chips">${changed}</div>${renderDiff(diffData.unified_diff)}`;
          }
        }
      }
    }

    function updateStepper(job) {
      const order = ['diff', 'gen', 'sandbox', 'repair', 'done'];
      const currentIdx = order.indexOf(job.stage);
      document.querySelectorAll('.stepper .step').forEach(el => {
        const key = el.dataset.step;
        const idx = order.indexOf(key);
        el.classList.remove('active', 'done', 'repair-active', 'error');
        if (job.status === 'error' && idx === Math.max(0, currentIdx)) {
          el.classList.add('error');
          return;
        }
        if (job.stage === 'done') {
          if (key === 'repair' && !job.repair_attempted) return;
          el.classList.add('done');
          return;
        }
        if (idx < currentIdx) {
          if (key === 'repair' && !job.repair_attempted) return;
          el.classList.add('done');
        } else if (idx === currentIdx) {
          el.classList.add(key === 'repair' ? 'repair-active' : 'active');
        }
      });
    }

    function renderLiveJob(job) {
      const box = document.getElementById('liveJobBox');
      box.classList.add('show');
      document.getElementById('liveJobTitle').textContent =
        job.status === 'completed'
          ? `Completed commit ${job.sha}`
          : job.status === 'error'
            ? `Job failed for ${job.sha}: ${job.error}`
            : `Generating & running unit tests for ${job.sha}...`;
      document.getElementById('liveJobElapsed').textContent = `${job.elapsed_seconds}s`;
      updateStepper(job);

      const con = document.getElementById('liveConsole');
      con.innerHTML = (job.logs || []).map(l =>
        `<div class="log-line"><span class="log-t">${escapeHtml(l.t)}</span><span class="log-tag ${escapeHtml(l.tag)}">[${escapeHtml(l.tag)}]</span><span>${escapeHtml(l.text.replace(/^\\[[A-Z]+\\]\\s*/, ''))}</span></div>`
      ).join('');
      con.scrollTop = con.scrollHeight;
    }

    async function pollJob(jobId) {
      try {
        const job = await fetchJson(`/api/jobs/${encodeURIComponent(jobId)}`);
        renderLiveJob(job);
        if (job.status === 'completed' || job.status === 'error') {
          clearInterval(state.jobPollTimer);
          state.jobPollTimer = null;
          state.activeJobId = null;
          const btn = document.getElementById('runBtn');
          btn.disabled = false;
          btn.textContent = 'Generate & Run Tests';
          await loadRuns(false);
          if (job.report && job.report.run_id) {
            state.activeTab = 'tests';
            await selectRun(job.report.run_id);
          }
        }
      } catch (err) {
        clearInterval(state.jobPollTimer);
        state.jobPollTimer = null;
        showBanner(`Job polling error: ${err.message}`);
      }
    }

    document.getElementById('recentCommits').onchange = (e) => {
      if (e.target.value) document.getElementById('shaInput').value = e.target.value;
    };
    document.getElementById('statusFilter').onchange = renderRunList;
    document.getElementById('searchInput').oninput = renderRunList;
    document.getElementById('refreshBtn').onclick = () => loadRuns(true);

    document.getElementById('copyCodeBtn').onclick = async () => {
      if (!state.currentDetail || !state.currentDetail.generated_test_code) return;
      try {
        await navigator.clipboard.writeText(state.currentDetail.generated_test_code);
        const btn = document.getElementById('copyCodeBtn');
        btn.textContent = 'Copied!';
        setTimeout(() => { btn.textContent = 'Copy Code'; }, 1400);
      } catch (_) {}
    };

    document.getElementById('downloadCodeBtn').onclick = () => {
      const d = state.currentDetail;
      if (!d || !d.generated_test_code) return;
      const blob = new Blob([d.generated_test_code], { type: 'text/x-python' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `test_delta_${d.short_sha}.py`;
      a.click();
      URL.revokeObjectURL(url);
    };

    document.getElementById('runBtn').onclick = async () => {
      const sha = document.getElementById('shaInput').value.trim();
      if (!sha) {
        showBanner('Enter or select a commit SHA (e.g., HEAD) first.');
        return;
      }
      hideBanner();
      const btn = document.getElementById('runBtn');
      btn.disabled = true;
      btn.textContent = 'Running...';
      try {
        const job = await fetchJson('/api/jobs', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ sha, allow_repair: true }),
        });
        state.activeJobId = job.job_id;
        renderLiveJob(job);
        if (state.jobPollTimer) clearInterval(state.jobPollTimer);
        state.jobPollTimer = setInterval(() => pollJob(job.job_id), 400);
      } catch (err) {
        btn.disabled = false;
        btn.textContent = 'Generate & Run Tests';
        showBanner(`Failed to start run: ${err.message}`);
      }
    };

    loadHealthAndCommits();
    loadRuns(false);
    setInterval(() => {
      if (document.getElementById('autoRefresh').checked && !state.activeJobId) {
        loadRuns(true);
      }
    }, 5000);
  </script>
</body>
</html>
"""

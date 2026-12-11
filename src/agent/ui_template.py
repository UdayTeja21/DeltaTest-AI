"""Single-page HTML/CSS/JS template for the Delta Test AI dynamic dashboard."""

DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Delta Test AI — Unit Test Generator</title>
  <link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Cdefs%3E%3ClinearGradient id='g' x1='0' y1='0' x2='1' y2='1'%3E%3Cstop offset='0%25' stop-color='%233b82f6'/%3E%3Cstop offset='100%25' stop-color='%238b5cf6'/%3E%3C/linearGradient%3E%3C/defs%3E%3Crect width='64' height='64' rx='16' fill='url(%23g)'/%3E%3Cpath d='M32 14L50 48H14L32 14Z' fill='none' stroke='%23ffffff' stroke-width='5' stroke-linejoin='round'/%3E%3C/svg%3E" />
  <style>
    :root {
      --bg: #080a0f;
      --header-bg: #0b0e15;
      --panel: #0f1219;
      --panel-hdr: #121620;
      --panel-2: #151923;
      --panel-3: #1c2230;
      --panel-subtle: #0c0f16;
      --code-bg: #07090d;
      --border: #1e2433;
      --border-strong: #2a3245;
      --text: #eef2f9;
      --muted: #8492a8;
      --sha-color: #dbeafe;
      --chip-text: #cbd5e1;
      --cmd-bg: #181e2c;
      --cmd-border: #2c364d;
      --cmd-text: #f1f5f9;
      --accent: #3b82f6;
      --accent-2: #7c3aed;
      --passed: #22c55e;
      --passed-bg: rgba(34, 197, 94, 0.13);
      --failed: #ef4444;
      --failed-bg: rgba(239, 68, 68, 0.14);
      --skipped: #f59e0b;
      --skipped-bg: rgba(245, 158, 11, 0.14);
      --error: #fb7185;
      --error-bg: rgba(251, 113, 133, 0.14);
      --repair: #a78bfa;
      --repair-bg: rgba(167, 139, 250, 0.15);
      --mono: "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace;
      --sans: "Inter", system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
    }
    [data-theme="light"] {
      --bg: #f3f6fb;
      --header-bg: #ffffff;
      --panel: #ffffff;
      --panel-hdr: #f8fafc;
      --panel-2: #f1f5f9;
      --panel-3: #e2e8f0;
      --panel-subtle: #f8fafc;
      --code-bg: #f8fafc;
      --border: #e2e8f0;
      --border-strong: #cbd5e1;
      --text: #0f172a;
      --muted: #475569;
      --sha-color: #1d4ed8;
      --chip-text: #334155;
      --cmd-bg: #0f172a;
      --cmd-border: #0f172a;
      --cmd-text: #ffffff;
      --passed: #15803d;
      --passed-bg: rgba(22, 163, 74, 0.12);
      --failed: #dc2626;
      --failed-bg: rgba(220, 38, 38, 0.11);
      --skipped: #b45309;
      --skipped-bg: rgba(217, 119, 6, 0.12);
      --error: #be123c;
      --error-bg: rgba(190, 18, 60, 0.11);
      --repair: #6d28d9;
      --repair-bg: rgba(109, 40, 217, 0.11);
    }
    * { box-sizing: border-box; }
    html, body {
      max-width: 100%;
      overflow-x: hidden;
    }
    body {
      margin: 0;
      font-family: var(--sans);
      background: var(--bg);
      color: var(--text);
      line-height: 1.45;
      -webkit-font-smoothing: antialiased;
      transition: background-color 0.25s ease, color 0.25s ease;
    }
    header {
      background: var(--header-bg);
      border-bottom: 1px solid var(--border);
      position: sticky;
      top: 0;
      z-index: 20;
      padding: 12px 24px 12px;
      transition: background-color 0.25s ease, border-color 0.25s ease;
    }
    .header-inner { max-width: 1460px; margin: 0 auto; display: flex; flex-direction: column; gap: 10px; }
    .header-top {
      display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px;
    }
    .header-right { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
    .brand { display: flex; align-items: center; gap: 12px; }
    .logo {
      width: 34px; height: 34px; border-radius: 9px;
      background: linear-gradient(135deg, #3b82f6, #8b5cf6);
      display: grid; place-items: center;
      font-weight: 800; font-size: 16px; color: #fff;
      box-shadow: 0 2px 12px rgba(59, 130, 246, 0.25);
      flex-shrink: 0;
    }
    .brand h1 { margin: 0; font-size: 16px; font-weight: 700; display: flex; align-items: center; gap: 8px; letter-spacing: -0.01em; }
    .live-pill {
      display: inline-flex; align-items: center; gap: 5px;
      padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 600;
      background: rgba(34, 197, 94, 0.14); color: #4ade80; border: 1px solid rgba(34, 197, 94, 0.25);
    }
    .live-dot {
      width: 6px; height: 6px; border-radius: 50%;
      background: var(--passed);
      box-shadow: 0 0 6px var(--passed);
      display: inline-block;
    }
    .ver-pill {
      padding: 2px 7px; border-radius: 6px; font-size: 11px; font-weight: 600;
      font-family: var(--mono); color: var(--muted);
      background: var(--panel-2); border: 1px solid var(--border);
    }
    .meta-line { font-size: 11.5px; color: var(--muted); font-family: var(--mono); margin-top: 2px; }
    .controls {
      display: flex; flex-wrap: wrap; align-items: center; gap: 8px;
      padding-top: 8px; border-top: 1px solid rgba(30, 36, 51, 0.7);
    }
    .controls select#recentCommits { flex: 1; min-width: 240px; }
    .kbd {
      display: inline-block; margin-left: 6px; padding: 1px 5px; border-radius: 4px;
      font-family: var(--mono); font-size: 10px; font-weight: 600; color: var(--muted);
      background: rgba(255, 255, 255, 0.05); border: 1px solid var(--border-strong);
    }
    input, select, button {
      font-family: inherit; font-size: 12.5px; border-radius: 7px;
      border: 1px solid var(--border-strong); background: var(--panel); color: var(--text);
      padding: 7px 11px;
    }
    input::placeholder { color: #5b677c; }
    input:focus, select:focus { outline: none; border-color: var(--accent); box-shadow: 0 0 0 2px rgba(59, 130, 246, 0.18); }
    button { cursor: pointer; font-weight: 600; transition: all 0.15s ease; background: var(--panel-2); }
    button:hover:not(:disabled) { background: var(--panel-3); border-color: #364158; }
    button.primary { background: var(--accent); border-color: var(--accent); color: #fff; }
    button.primary:hover:not(:disabled) { background: #2563eb; border-color: #2563eb; }
    button.cmd-btn { background: var(--cmd-bg); border-color: var(--cmd-border); color: var(--cmd-text); }
    button.cmd-btn .kbd { color: var(--cmd-text); background: rgba(148, 163, 184, 0.22); border-color: rgba(148, 163, 184, 0.35); }
    button.primary .kbd { color: #ffffff; background: rgba(255, 255, 255, 0.18); border-color: rgba(255, 255, 255, 0.35); }
    button.cmd-btn:hover:not(:disabled) { opacity: 0.92; border-color: var(--accent); }
    button:disabled { opacity: 0.5; cursor: not-allowed; }

    main { max-width: 1460px; margin: 0 auto; padding: 14px 24px 36px; }

    /* Unified Horizontal KPI Strip */
    .kpis {
      display: grid;
      grid-template-columns: repeat(7, minmax(110px, 1fr));
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 10px;
      margin-bottom: 14px;
      overflow: hidden;
    }
    @media (max-width: 1080px) { .kpis { grid-template-columns: repeat(auto-fit, minmax(145px, 1fr)); } }
    .kpi {
      padding: 12px 16px;
      border-right: 1px solid var(--border);
      display: flex; flex-direction: column; justify-content: center;
      min-width: 0;
    }
    .kpi:last-child { border-right: none; }
    .kpi-top { display: flex; align-items: baseline; gap: 7px; flex-wrap: wrap; }
    .kpi .value { font-size: 20px; font-weight: 700; letter-spacing: -0.02em; line-height: 1.2; }
    .kpi .label { font-size: 10.5px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.05em; margin-top: 4px; font-weight: 600; }
    .kpi.passed .value { color: var(--passed); }
    .kpi.failed .value { color: var(--failed); }
    .kpi.skipped .value { color: var(--skipped); }
    .kpi.repair .value { color: var(--repair); }
    .kpi-sub-pill {
      font-size: 10.5px; font-weight: 700; padding: 1px 6px; border-radius: 999px;
      background: var(--passed-bg); color: #4ade80; font-family: var(--mono);
    }

    /* Live Job Drawer */
    .live-job {
      background: var(--panel);
      border: 1px solid rgba(59, 130, 246, 0.45);
      border-radius: 10px;
      padding: 14px 16px;
      margin-bottom: 14px;
      box-shadow: 0 8px 24px rgba(0, 0, 0, 0.35);
      display: none;
    }
    .live-job.show { display: block; }
    .live-top {
      display: flex; align-items: center; justify-content: space-between;
      gap: 10px; margin-bottom: 10px;
    }
    .stepper {
      display: grid;
      grid-template-columns: repeat(5, 1fr);
      gap: 8px;
      margin-bottom: 10px;
    }
    @media (max-width: 720px) { .stepper { grid-template-columns: 1fr 1fr; } }
    .step {
      padding: 8px 10px;
      border-radius: 7px;
      border: 1px solid var(--border);
      background: var(--panel-2);
      font-size: 12px;
      color: var(--muted);
      display: flex; align-items: center; gap: 8px;
    }
    .step .dot {
      width: 8px; height: 8px; border-radius: 50%;
      background: var(--border-strong); flex-shrink: 0;
    }
    .step.active {
      border-color: var(--accent);
      color: var(--text);
      background: rgba(59, 130, 246, 0.14);
    }
    .step.active .dot {
      background: var(--accent);
      box-shadow: 0 0 0 4px rgba(59, 130, 246, 0.2);
      animation: pulse 1.2s infinite;
    }
    .step.done { border-color: rgba(34, 197, 94, 0.35); color: #4ade80; background: rgba(34, 197, 94, 0.06); }
    .step.done .dot { background: var(--passed); }
    .step.repair-active { border-color: var(--repair); color: var(--repair); background: rgba(167, 139, 250, 0.1); }
    .step.repair-active .dot { background: var(--repair); }
    .step.error { border-color: var(--failed); color: var(--failed); background: rgba(239, 68, 68, 0.08); }
    .step.error .dot { background: var(--failed); }
    @keyframes pulse {
      0%, 100% { opacity: 1; }
      50% { opacity: 0.4; }
    }
    .live-console {
      background: var(--code-bg);
      border: 1px solid var(--border);
      border-radius: 7px;
      padding: 10px 12px;
      font-family: var(--mono);
      font-size: 11.5px;
      max-height: 165px;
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
      grid-template-columns: 360px minmax(0, 1fr);
      gap: 14px;
      align-items: start;
    }
    .layout > * { min-width: 0; }
    @media (max-width: 1024px) { .layout { grid-template-columns: 1fr; } }

    .card {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 10px;
      overflow: hidden;
    }
    .card-header {
      display: flex; align-items: center; justify-content: space-between; gap: 8px;
      padding: 11px 16px;
      border-bottom: 1px solid var(--border);
      background: var(--panel-hdr);
      font-weight: 600; font-size: 13.5px;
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
    .run-item:hover { background: rgba(59, 130, 246, 0.06); }
    .run-item.active {
      background: rgba(59, 130, 246, 0.11);
      border-left: 3px solid var(--accent);
      padding-left: 13px;
    }
    .run-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 4px; }
    .sha { font-family: var(--mono); font-size: 12px; font-weight: 700; color: var(--sha-color); }
    .badge {
      display: inline-flex; align-items: center; gap: 4px;
      padding: 2px 8px; border-radius: 999px;
      font-size: 10.5px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.03em;
    }
    .badge.passed { color: #4ade80; background: var(--passed-bg); border: 1px solid rgba(34, 197, 94, 0.25); }
    .badge.failed { color: #f87171; background: var(--failed-bg); border: 1px solid rgba(239, 68, 68, 0.25); }
    .badge.skipped { color: #fbbf24; background: var(--skipped-bg); border: 1px solid rgba(245, 158, 11, 0.25); }
    .badge.error { color: #fb7185; background: var(--error-bg); border: 1px solid rgba(251, 113, 133, 0.25); }
    .badge.repair { color: #c4b5fd; background: var(--repair-bg); border: 1px solid rgba(167, 139, 250, 0.28); }
    .run-msg { font-size: 13px; color: var(--text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .run-sub {
      margin-top: 5px; font-size: 11px; color: var(--muted);
      display: flex; justify-content: space-between; gap: 8px; font-family: var(--mono);
    }

    /* Detail Pane */
    .detail-body { padding: 16px; }
    .summary-strip {
      display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
      gap: 12px;
      padding: 12px 15px;
      border-radius: 8px;
      background: var(--panel-hdr);
      border: 1px solid var(--border);
      margin-bottom: 12px;
    }
    .suite-title { font-size: 14px; font-weight: 700; display: flex; align-items: center; gap: 10px; }
    .progress-wrap { width: 230px; max-width: 100%; }
    .progress-bar {
      height: 6px; border-radius: 999px; background: var(--panel-3);
      border: 1px solid var(--border); overflow: hidden; display: flex;
    }
    .progress-pass { background: var(--passed); height: 100%; }
    .progress-fail { background: var(--failed); height: 100%; }
    .progress-caption { font-size: 11px; color: var(--muted); margin-top: 5px; text-align: right; font-family: var(--mono); }

    .detail-meta {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
      gap: 12px;
      margin-bottom: 12px;
      padding: 12px 14px;
      background: var(--panel-hdr);
      border-radius: 8px;
      border: 1px solid var(--border);
      font-size: 12px;
    }
    .detail-meta .k { color: var(--muted); display: block; margin-bottom: 3px; font-size: 11px; }
    .detail-meta .v { font-family: var(--mono); font-size: 11.5px; word-break: break-all; color: var(--sha-color); }

    .file-chips { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 12px; }
    .chip {
      display: inline-flex; align-items: center; gap: 5px;
      font-family: var(--mono); font-size: 11px; padding: 3px 9px;
      border-radius: 6px; background: var(--panel-2); border: 1px solid var(--border-strong); color: var(--chip-text);
    }

    /* Underline Tabs matching reference UI */
    .tabs {
      display: flex; flex-wrap: wrap; gap: 18px;
      border-bottom: 1px solid var(--border);
      margin-bottom: 14px;
    }
    .tab-btn {
      background: transparent; border: none; border-bottom: 2px solid transparent;
      border-radius: 0; color: var(--muted); padding: 8px 2px 10px; font-size: 12.5px;
    }
    .tab-btn:hover:not(:disabled) { background: transparent; color: var(--text); border-color: transparent; }
    .tab-btn.active {
      background: transparent; color: var(--text);
      border-bottom: 2px solid var(--accent);
    }

    /* Clean Minimalist Unit Test Rows */
    .test-table {
      border: 1px solid var(--border);
      border-radius: 8px;
      overflow: hidden;
      background: var(--panel-subtle);
    }
    .test-row {
      display: grid;
      grid-template-columns: 22px 1fr 86px 150px 1fr 22px;
      gap: 10px;
      align-items: center;
      padding: 9px 14px;
      border-bottom: 1px solid var(--border);
      font-size: 12.5px;
      transition: background 0.12s;
    }
    .test-row:hover { background: rgba(255, 255, 255, 0.025); }
    .test-row:last-child { border-bottom: none; }
    @media (max-width: 900px) {
      .test-row { grid-template-columns: 22px 1fr 82px; }
      .test-row .col-file, .test-row .test-pretty, .test-row .col-chev { display: none; }
    }
    .tc-icon { font-weight: 800; font-size: 13px; text-align: center; }
    .tc-icon.passed { color: var(--passed); }
    .tc-icon.failed, .tc-icon.error { color: var(--failed); }
    .tc-icon.skipped { color: var(--skipped); }
    .test-fn { font-family: var(--mono); font-size: 12.5px; color: var(--text); word-break: break-word; }
    .test-pretty { font-size: 11.5px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; text-align: right; }
    .col-file { font-family: var(--mono); font-size: 11px; color: var(--muted); text-align: right; }
    .col-chev { color: var(--muted); font-size: 11px; text-align: center; }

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
      background: var(--code-bg);
      overflow: auto;
      max-height: 54vh;
      font-family: var(--mono);
      font-size: 12px;
      line-height: 1.55;
    }
    .code-line { display: flex; padding: 0 12px; }
    .code-line:hover { background: rgba(128, 128, 128, 0.08); }
    .ln {
      user-select: none; color: var(--muted); min-width: 38px;
      text-align: right; padding-right: 14px; border-right: 1px solid var(--border); margin-right: 12px;
    }
    .src { white-space: pre; }
    .tok-kw { color: #c084fc; font-weight: 600; }
    .tok-str { color: #86efac; }
    .tok-com { color: #64748b; font-style: italic; }
    .tok-def { color: #60a5fa; font-weight: 600; }
    .tok-dec { color: #fbbf24; }
    [data-theme="light"] .tok-kw { color: #7e22ce; }
    [data-theme="light"] .tok-str { color: #15803d; }
    [data-theme="light"] .tok-def { color: #1d4ed8; }
    [data-theme="light"] .tok-dec { color: #b45309; }
    .diff-add { background: rgba(34, 197, 94, 0.14); color: #bbf7d0; }
    .diff-del { background: rgba(239, 68, 68, 0.14); color: #fecaca; }
    .diff-hunk { background: rgba(79, 140, 255, 0.12); color: #93c5fd; font-weight: 600; }
    [data-theme="light"] .diff-add { color: #166534; }
    [data-theme="light"] .diff-del { color: #991b1b; }
    [data-theme="light"] .diff-hunk { color: #1d4ed8; }

    pre.raw {
      margin: 0; padding: 14px;
      background: var(--code-bg); border: 1px solid var(--border); border-radius: 8px;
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

    /* Repository Source & Commit Scanner */
    .source-card {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 12px;
      margin-bottom: 16px;
      overflow: hidden;
    }
    .source-header {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      padding: 12px 16px;
      background: var(--panel-2);
      border-bottom: 1px solid var(--border);
    }
    .source-tabs { display: flex; flex-wrap: wrap; gap: 6px; }
    .source-tab {
      background: transparent;
      border: 1px solid var(--border);
      color: var(--muted);
      padding: 6px 12px;
      font-size: 12.5px;
    }
    .source-tab.active {
      background: rgba(79, 140, 255, 0.16);
      border-color: var(--accent);
      color: var(--text);
    }
    .source-body { padding: 14px 16px; }
    .source-pane { display: none; }
    .source-pane.active { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
    .source-pane input[type="text"],
    .source-pane input[type="password"] { flex: 1; min-width: 190px; }
    .upload-drop {
      display: flex; flex-wrap: wrap; align-items: center; gap: 10px; width: 100%;
      padding: 12px 14px; border: 1px dashed var(--border-strong); border-radius: 10px;
      background: var(--panel-subtle);
    }
    .upload-hint { font-size: 12px; color: var(--muted); flex: 1; min-width: 220px; }
    .file-btn {
      display: inline-flex; align-items: center; gap: 6px;
      padding: 7px 12px; border-radius: 8px; font-size: 13px; font-weight: 600;
      cursor: pointer; border: 1px solid var(--border-strong); background: var(--panel-2); color: var(--text);
    }
    .file-btn.primary { background: var(--accent); border-color: var(--accent); color: #fff; }
    .file-btn:hover { filter: brightness(1.08); }
    .scan-bar {
      display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px;
      margin-top: 12px; padding: 10px 12px; border-radius: 8px;
      background: var(--panel-subtle); border: 1px solid var(--border); font-size: 12px;
    }
    .scan-stats { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
    .badge.source-github { color: #93c5fd; background: rgba(79, 140, 255, 0.16); }
    .badge.source-upload { color: #86efac; background: rgba(34, 197, 94, 0.15); }
    .badge.source-local { color: #cbd5e1; background: rgba(148, 163, 184, 0.16); }
    [data-theme="light"] .badge.source-github { color: #1d4ed8; }
    [data-theme="light"] .badge.source-upload { color: #15803d; }
    [data-theme="light"] .badge.source-local { color: #334155; }
    .commit-explorer {
      margin-top: 12px;
      border: 1px solid var(--border);
      border-radius: 10px;
      overflow: hidden;
      background: var(--panel-subtle);
    }
    .commit-toolbar {
      display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px;
      padding: 10px 12px; background: var(--panel-2); border-bottom: 1px solid var(--border);
    }
    .commit-toolbar-left, .commit-toolbar-right {
      display: flex; flex-wrap: wrap; align-items: center; gap: 8px;
    }
    .commit-list { max-height: 250px; overflow-y: auto; }
    .commit-row {
      display: grid;
      grid-template-columns: 28px 86px 1fr auto auto;
      gap: 10px;
      align-items: center;
      padding: 8px 12px;
      border-bottom: 1px solid var(--border);
      font-size: 12.5px;
    }
    .commit-row:last-child { border-bottom: none; }
    .commit-row:hover { background: rgba(79, 140, 255, 0.07); }
    .commit-row input[type="checkbox"] { width: 15px; height: 15px; padding: 0; cursor: pointer; }
    .commit-msg { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .commit-meta { font-size: 11px; color: var(--muted); white-space: nowrap; }
    @media (max-width: 840px) {
      .commit-row { grid-template-columns: 26px 76px 1fr; }
      .commit-row .commit-meta { display: none; }
    }
    .step.skipped-ok {
      border-color: rgba(34, 197, 94, 0.28);
      color: #94a3b8;
      background: rgba(34, 197, 94, 0.06);
    }
    .step.skipped-ok .dot { background: #64748b; }
    .tc-filter-bar {
      display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
      gap: 8px; margin-bottom: 10px;
    }
    .tc-pills { display: flex; flex-wrap: wrap; gap: 6px; }
    .tc-pill {
      padding: 4px 10px; font-size: 11.5px; border-radius: 999px;
      border: 1px solid var(--border); background: var(--panel-2); color: var(--muted);
    }
    .tc-pill.active {
      background: rgba(79, 140, 255, 0.16); border-color: var(--accent); color: var(--text);
    }
    .modal-backdrop {
      position: fixed; inset: 0; background: rgba(4, 7, 13, 0.72);
      display: none; align-items: center; justify-content: center;
      z-index: 100; padding: 16px;
    }
    .modal-backdrop.show { display: flex; }
    .modal {
      width: 100%; max-width: 480px; max-height: 90vh; overflow-y: auto;
      background: var(--panel); border: 1px solid var(--border);
      border-radius: 14px; padding: 20px;
      box-shadow: 0 20px 50px rgba(0, 0, 0, 0.55);
    }
    .modal h3 { margin: 0 0 6px; font-size: 16px; }
    .modal p { margin: 0 0 14px; font-size: 13px; color: var(--muted); }
    .format-grid {
      display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-bottom: 14px;
    }
    .format-opt {
      text-align: left; padding: 14px; border-radius: 10px;
      border: 1px solid var(--border); background: var(--panel-2);
      display: flex; flex-direction: column; gap: 6px;
    }
    .format-opt:hover { border-color: var(--accent); background: rgba(79, 140, 255, 0.12); }
    .format-opt .fmt-title { font-weight: 700; font-size: 14px; color: var(--text); }
    .format-opt .fmt-desc { font-size: 11.5px; color: var(--muted); font-weight: 400; line-height: 1.4; }

    /* Center-Screen Repo Connect & Scan Overlay */
    .center-overlay {
      position: fixed; inset: 0; z-index: 150;
      background: rgba(5, 9, 18, 0.78);
      backdrop-filter: blur(8px);
      display: none; align-items: center; justify-content: center;
      padding: 20px;
    }
    .center-overlay.show { display: flex; animation: fadeIn 0.2s ease-out; }
    @keyframes fadeIn { from { opacity: 0; } to { opacity: 1; } }
    @keyframes popIn {
      from { opacity: 0; transform: scale(0.92) translateY(8px); }
      to { opacity: 1; transform: scale(1) translateY(0); }
    }
    .scan-modal {
      width: 100%; max-width: 440px;
      background: linear-gradient(180deg, #131c2e 0%, #0d1422 100%);
      border: 1px solid rgba(79, 140, 255, 0.45);
      border-radius: 16px;
      padding: 26px 24px;
      text-align: center;
      box-shadow: 0 24px 64px rgba(0, 0, 0, 0.65), 0 0 40px rgba(79, 140, 255, 0.16);
      animation: popIn 0.25s cubic-bezier(0.16, 1, 0.3, 1);
    }
    .orbit-loader {
      position: relative; width: 72px; height: 72px; margin: 0 auto 16px;
      display: grid; place-items: center;
    }
    .orbit-ring {
      position: absolute; inset: 0; border-radius: 50%;
      border: 3px solid transparent;
      border-top-color: var(--accent);
      border-right-color: var(--accent-2);
      animation: spinOrbit 1s linear infinite;
    }
    .orbit-ring.inner {
      inset: 10px; border-width: 2.5px;
      border-top-color: #34d399; border-left-color: rgba(52, 211, 153, 0.3);
      border-right-color: transparent;
      animation: spinOrbitRev 1.4s linear infinite;
    }
    .orbit-core {
      width: 26px; height: 26px; border-radius: 8px;
      background: linear-gradient(135deg, var(--accent), var(--accent-2));
      display: grid; place-items: center; font-weight: 800; font-size: 13px; color: #fff;
      animation: pulse 1.4s ease-in-out infinite;
    }
    @keyframes spinOrbit { to { transform: rotate(360deg); } }
    @keyframes spinOrbitRev { to { transform: rotate(-360deg); } }
    .scan-modal h3 { margin: 0 0 6px; font-size: 17px; }
    .scan-modal .scan-sub { font-size: 12.5px; color: var(--muted); margin: 0 0 16px; min-height: 18px; }
    .scan-steps-mini {
      display: flex; flex-direction: column; gap: 6px; text-align: left;
      margin-bottom: 16px; padding: 10px 12px;
      background: rgba(8, 12, 22, 0.65); border: 1px solid var(--border); border-radius: 10px;
      font-size: 12px;
    }
    .scan-mini-item { display: flex; align-items: center; gap: 8px; color: var(--muted); transition: color 0.2s; }
    .scan-mini-item.active { color: #93c5fd; font-weight: 600; }
    .scan-mini-item.done { color: var(--passed); }
    .scan-mini-dot { width: 8px; height: 8px; border-radius: 50%; background: var(--border); flex-shrink: 0; }
    .scan-mini-item.active .scan-mini-dot { background: var(--accent); box-shadow: 0 0 8px var(--accent); animation: pulse 1s infinite; }
    .scan-mini-item.done .scan-mini-dot { background: var(--passed); }
    .shimmer-bar {
      height: 6px; border-radius: 999px; background: #0a101d; border: 1px solid var(--border); overflow: hidden;
    }
    .shimmer-bar-fill {
      width: 45%; height: 100%; border-radius: 999px;
      background: linear-gradient(90deg, var(--accent), #a78bfa, #34d399);
      animation: shimmerSlide 1.3s ease-in-out infinite;
    }
    @keyframes shimmerSlide {
      0% { transform: translateX(-110%); }
      100% { transform: translateX(240%); }
    }

    /* Compact Launch Toast */
    .launch-toast {
      position: fixed; bottom: 22px; right: 22px; z-index: 140;
      display: none; align-items: center; gap: 10px;
      padding: 12px 16px; border-radius: 12px;
      background: #131d31; border: 1px solid rgba(79, 140, 255, 0.55);
      box-shadow: 0 12px 32px rgba(0, 0, 0, 0.5);
      font-size: 13px; font-weight: 600;
    }
    .launch-toast.show { display: flex; animation: popIn 0.22s ease-out; }
    .launch-spinner {
      width: 16px; height: 16px; border-radius: 50%;
      border: 2.5px solid rgba(79, 140, 255, 0.25);
      border-top-color: var(--accent);
      animation: spinOrbit 0.75s linear infinite;
    }

    /* Enhanced Dynamic 5-Step Pipeline & Modern UI Micro-Animations */
    .pipe-progress-wrap { margin-bottom: 14px; }
    .pipe-progress-head {
      display: flex; justify-content: space-between; align-items: center;
      font-size: 11.5px; color: var(--muted); margin-bottom: 7px; font-family: var(--mono);
    }
    .pipe-progress-track {
      height: 5px; border-radius: 999px; background: rgba(148, 163, 184, 0.14);
      border: 1px solid var(--border); overflow: hidden; position: relative;
    }
    .pipe-progress-fill {
      height: 100%; width: 0%; border-radius: 999px; position: relative;
      background: linear-gradient(90deg, #3b82f6, #8b5cf6, #10b981);
      background-size: 200% 100%;
      box-shadow: 0 0 12px rgba(59, 130, 246, 0.45);
      transition: width 0.52s cubic-bezier(0.22, 1, 0.36, 1);
      animation: gradientFlow 2.2s linear infinite;
    }
    .pipe-progress-fill::after {
      content: ""; position: absolute; right: 0; top: -2px; bottom: -2px; width: 14px;
      border-radius: 999px; background: rgba(255, 255, 255, 0.7); filter: blur(3px);
    }
    .pipe-progress-fill.error { background: linear-gradient(90deg, #ef4444, #fb7185); box-shadow: 0 0 12px rgba(239, 68, 68, 0.45); }
    @keyframes gradientFlow { 0% { background-position: 0% 50%; } 100% { background-position: 200% 50%; } }

    .stepper { gap: 10px; }
    .step {
      position: relative; overflow: hidden;
      border-radius: 10px; padding: 10px 12px;
      transition: transform 0.28s cubic-bezier(0.22, 1, 0.36, 1), border-color 0.25s ease, box-shadow 0.28s ease, background-color 0.25s ease;
    }
    .step::before {
      content: ""; position: absolute; top: 0; left: 0; right: 0; height: 2px;
      background: transparent; transition: background 0.3s ease;
    }
    .step.active {
      transform: translateY(-2px);
      border-color: rgba(59, 130, 246, 0.7);
      box-shadow: 0 8px 22px rgba(59, 130, 246, 0.22), inset 0 1px 0 rgba(255, 255, 255, 0.08);
    }
    .step.active::before { background: linear-gradient(90deg, transparent, #60a5fa, #a78bfa, transparent); }
    .step.active::after {
      content: ""; position: absolute; inset: 0;
      background: linear-gradient(105deg, transparent 20%, rgba(96, 165, 250, 0.16) 50%, transparent 80%);
      animation: shimmerSlide 1.4s cubic-bezier(0.4, 0, 0.2, 1) infinite; pointer-events: none;
    }
    .step.active .dot {
      animation: beaconRing 1.3s ease-out infinite;
    }
    .step.done {
      border-color: rgba(34, 197, 94, 0.45);
      box-shadow: 0 4px 14px rgba(34, 197, 94, 0.12);
      animation: stepPop 0.38s cubic-bezier(0.16, 1, 0.3, 1);
    }
    .step.done::before { background: linear-gradient(90deg, rgba(34, 197, 94, 0.25), #22c55e, rgba(34, 197, 94, 0.25)); }
    .step.repair-active {
      transform: translateY(-2px);
      box-shadow: 0 8px 22px rgba(167, 139, 250, 0.22);
    }
    .step.error { animation: errorShake 0.36s ease-in-out; }
    @keyframes beaconRing {
      0% { box-shadow: 0 0 0 0 rgba(59, 130, 246, 0.55); transform: scale(1); }
      70% { box-shadow: 0 0 0 7px rgba(59, 130, 246, 0); transform: scale(1.15); }
      100% { box-shadow: 0 0 0 0 rgba(59, 130, 246, 0); transform: scale(1); }
    }
    @keyframes stepPop {
      0% { transform: scale(0.94); opacity: 0.75; }
      55% { transform: scale(1.03); opacity: 1; }
      100% { transform: scale(1); opacity: 1; }
    }
    .card, .source-card, .live-job.show {
      animation: fadeIn 0.24s ease-out;
    }
    .kpi { transition: background-color 0.2s ease, transform 0.2s ease; }
    .kpi:hover { background: var(--panel-2); }
    .chip { transition: transform 0.16s ease, border-color 0.16s ease; }
    .chip:hover { transform: translateY(-1px); border-color: var(--accent); }

    /* Clean Developer-Friendly Output Area */
    .verdict-hero {
      display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 14px;
      padding: 16px 18px; border-radius: 12px; margin-bottom: 14px;
      border: 1px solid var(--border); background: var(--panel-hdr);
    }
    .verdict-hero.passed { border-color: rgba(34, 197, 94, 0.35); background: linear-gradient(135deg, rgba(34, 197, 94, 0.08), var(--panel-hdr)); }
    .verdict-hero.failed, .verdict-hero.error { border-color: rgba(239, 68, 68, 0.38); background: linear-gradient(135deg, rgba(239, 68, 68, 0.08), var(--panel-hdr)); }
    .verdict-title { font-size: 16px; font-weight: 700; color: var(--text); margin: 4px 0 2px; }
    .verdict-sub { font-size: 12.5px; color: var(--muted); }
    .mini-stats {
      display: grid; grid-template-columns: repeat(4, minmax(110px, 1fr)); gap: 10px; margin-bottom: 14px;
    }
    @media (max-width: 720px) { .mini-stats { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
    .mini-stat {
      padding: 10px 12px; border-radius: 9px; border: 1px solid var(--border); background: var(--panel-2);
    }
    .mini-stat .mk { font-size: 10.5px; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); font-weight: 600; }
    .mini-stat .mv { font-size: 15px; font-weight: 700; color: var(--text); margin-top: 3px; font-family: var(--mono); }
    .mini-stat .ms { font-size: 11px; color: var(--muted); margin-top: 3px; line-height: 1.3; }
    .guide-tip {
      margin-top: 10px; padding: 9px 12px; border-radius: 8px;
      background: rgba(59, 130, 246, 0.09); border: 1px solid rgba(59, 130, 246, 0.25);
      font-size: 12px; color: var(--text); line-height: 1.45;
    }
    .guide-tip.warn {
      background: rgba(245, 158, 11, 0.1); border-color: rgba(245, 158, 11, 0.32);
    }
    details.meta-drawer {
      border: 1px solid var(--border); border-radius: 9px; background: var(--panel-2);
      padding: 9px 13px; margin-bottom: 14px; font-size: 12.5px;
    }
    details.meta-drawer summary {
      cursor: pointer; font-weight: 600; color: var(--text); user-select: none;
      display: flex; align-items: center; justify-content: space-between; gap: 8px;
    }
    .tc-details { border-bottom: 1px solid var(--border); }
    .tc-details:last-child { border-bottom: none; }
    .tc-details summary {
      list-style: none; cursor: pointer;
      display: grid; grid-template-columns: 24px 1fr auto auto 20px; gap: 10px; align-items: center;
      padding: 11px 14px; transition: background 0.14s ease;
    }
    .tc-details summary::-webkit-details-marker { display: none; }
    .tc-details summary:hover { background: rgba(59, 130, 246, 0.06); }
    .tc-details[open] .col-chev { transform: rotate(180deg); }
    .col-chev { transition: transform 0.2s ease; }
    .tc-main { min-width: 0; }
    .tc-title { font-size: 13px; font-weight: 600; color: var(--text); text-transform: capitalize; }
    .tc-subfn { font-family: var(--mono); font-size: 11px; color: var(--muted); margin-top: 2px; word-break: break-word; }
    .tc-expand-body {
      padding: 10px 14px 12px 48px; background: var(--panel-hdr); border-top: 1px dashed var(--border);
      font-size: 12px; color: var(--muted); display: grid; gap: 4px;
    }
    .cov-line { display: flex; font-family: var(--mono); font-size: 11.5px; line-height: 1.5; padding: 0 10px; }
    .cov-line.cov-hit { background: rgba(34, 197, 94, 0.14); border-left: 3px solid var(--passed); }
    .cov-line.cov-miss { background: rgba(239, 68, 68, 0.14); border-left: 3px solid var(--failed); }
    .cov-line.cov-neutral { border-left: 3px solid transparent; }
    @media (max-width: 720px) {
      .tc-details summary { grid-template-columns: 22px 1fr auto 18px; }
      .tc-details .col-file { display: none; }
      .tc-expand-body { padding-left: 14px; }
    }
    @keyframes errorShake {
      0%, 100% { transform: translateX(0); }
      25% { transform: translateX(-4px); }
      75% { transform: translateX(4px); }
    }
    .batch-pills { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; }
    .batch-pill {
      font-family: var(--mono); font-size: 11px; padding: 3px 9px; border-radius: 999px;
      border: 1px solid var(--border); background: var(--panel-2); color: var(--muted);
      transition: all 0.2s ease;
    }
    .batch-pill.running { border-color: var(--accent); color: #93c5fd; background: rgba(79, 140, 255, 0.15); animation: pulse 1.2s infinite; }
    .batch-pill.passed { border-color: rgba(34, 197, 94, 0.45); color: var(--passed); background: var(--passed-bg); }
    .batch-pill.failed, .batch-pill.error { border-color: rgba(239, 68, 68, 0.45); color: var(--failed); background: var(--failed-bg); }
    .batch-pill.skipped { border-color: rgba(245, 158, 11, 0.45); color: var(--skipped); background: var(--skipped-bg); }
    .kpi.pop-reset .value { animation: stepPop 0.35s ease-out; }

    /* Dynamic Click Micro-Animations & Confirmation Popups */
    @keyframes clickPop {
      0% { transform: scale(1); }
      40% { transform: scale(0.95); box-shadow: 0 0 0 4px rgba(59, 130, 246, 0.28); }
      100% { transform: scale(1); }
    }
    .click-pop { animation: clickPop 0.28s cubic-bezier(0.22, 1, 0.36, 1); }

    .toast-stack {
      position: fixed; bottom: 20px; right: 20px; z-index: 160;
      display: flex; flex-direction: column; gap: 8px;
      max-width: 360px; pointer-events: none;
    }
    .toast-popup {
      pointer-events: auto;
      display: flex; align-items: flex-start; gap: 10px;
      padding: 11px 14px; border-radius: 10px;
      background: var(--panel); border: 1px solid var(--border-strong);
      border-left: 3px solid var(--accent);
      box-shadow: 0 12px 32px rgba(0, 0, 0, 0.38);
      font-size: 12.5px; color: var(--text);
      animation: popIn 0.22s cubic-bezier(0.16, 1, 0.3, 1);
      position: relative; overflow: hidden;
    }
    .toast-popup.success { border-left-color: var(--passed); }
    .toast-popup.warn { border-left-color: var(--skipped); }
    .toast-popup.error { border-left-color: var(--failed); }
    .toast-popup.closing { opacity: 0; transform: translateY(6px) scale(0.97); transition: all 0.2s ease; }
    .toast-icon { font-size: 14px; line-height: 1.2; flex-shrink: 0; }
    .toast-title { font-weight: 700; font-size: 12.5px; }
    .toast-detail { font-size: 11.5px; color: var(--muted); margin-top: 2px; }
    .toast-bar {
      position: absolute; bottom: 0; left: 0; height: 2px; width: 100%;
      background: var(--accent); transform-origin: left;
      animation: toastShrink 2.8s linear forwards;
    }
    .toast-popup.success .toast-bar { background: var(--passed); }
    @keyframes toastShrink { from { transform: scaleX(1); } to { transform: scaleX(0); } }

    .confirm-icon {
      width: 44px; height: 44px; border-radius: 12px;
      display: grid; place-items: center; font-size: 20px; margin-bottom: 12px;
      background: rgba(59, 130, 246, 0.14); border: 1px solid rgba(59, 130, 246, 0.35);
      animation: stepPop 0.35s ease-out;
    }
    .sec-badge-btn {
      display: inline-flex; align-items: center; gap: 6px;
      border-color: rgba(34, 197, 94, 0.35); color: var(--passed);
      background: var(--passed-bg);
    }
    .sec-grid {
      display: grid; grid-template-columns: 1fr; gap: 8px; margin: 12px 0 14px;
    }
    .sec-row {
      display: flex; align-items: center; justify-content: space-between; gap: 10px;
      padding: 8px 11px; border-radius: 8px;
      background: var(--panel-2); border: 1px solid var(--border); font-size: 12px;
    }
    [data-theme="light"] .scan-modal {
      background: linear-gradient(180deg, #ffffff 0%, #f8fafc 100%);
      box-shadow: 0 24px 64px rgba(15, 23, 42, 0.22);
    }
    [data-theme="light"] .scan-steps-mini { background: #f1f5f9; }
    [data-theme="light"] .launch-toast { background: #ffffff; box-shadow: 0 12px 32px rgba(15, 23, 42, 0.18); }
    [data-theme="light"] .pipe-progress-track, [data-theme="light"] .shimmer-bar { background: #e2e8f0; }

    /* Comprehensive Responsive Breakpoints: Laptop, Tablet, Mobile */
    .meta-line { overflow-wrap: anywhere; word-break: break-word; }
    .card-header { flex-wrap: wrap; }
    .suite-title { flex-wrap: wrap; }

    @media (max-width: 1180px) {
      .kpis { grid-template-columns: repeat(4, minmax(0, 1fr)); }
      .kpi { border-bottom: 1px solid var(--border); }
    }

    @media (max-width: 960px) {
      header { padding: 10px 16px; }
      main { padding: 12px 16px 28px; }
      .stepper { grid-template-columns: repeat(3, minmax(0, 1fr)); }
      .kpis { grid-template-columns: repeat(3, minmax(0, 1fr)); }
      .run-list { max-height: 44vh; }
    }

    @media (max-width: 720px) {
      .stepper { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      .stepper .step:last-child { grid-column: 1 / -1; }
      .header-top { flex-direction: column; align-items: stretch; gap: 10px; }
      .header-right { justify-content: flex-start; }
      .controls { gap: 6px; }
      .controls select#recentCommits { min-width: 0; flex: 1 1 100%; }
      .controls #shaInput { flex: 1 1 140px; min-width: 0; }
      .controls #runBtn { flex: 1 1 auto; justify-content: center; }
      .detail-body { padding: 12px; }
      .detail-meta { grid-template-columns: 1fr; }
      .tabs { gap: 12px; flex-wrap: nowrap; overflow-x: auto; -webkit-overflow-scrolling: touch; }
      .tab-btn { white-space: nowrap; flex-shrink: 0; }
      .sec-row { flex-direction: column; align-items: flex-start; gap: 6px; }
    }

    @media (max-width: 560px) {
      header { padding: 10px 12px; }
      main { padding: 10px 12px 24px; }
      .brand h1 { font-size: 15px; flex-wrap: wrap; }
      .kbd { display: none; }
      .header-right button { font-size: 11.5px; padding: 6px 9px; }
      .kpis { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      .kpi { padding: 10px 12px; }
      .kpi .value { font-size: 17px; }
      .stepper { grid-template-columns: 1fr; }
      .stepper .step:last-child { grid-column: auto; }
      .format-grid { grid-template-columns: 1fr; }
      .source-header, .source-body { padding: 10px 12px; }
      .source-pane input[type="text"],
      .source-pane input[type="password"] { min-width: 0; width: 100%; flex: 1 1 100%; }
      .upload-hint { min-width: 0; flex: 1 1 100%; }
      .toast-stack { left: 12px; right: 12px; bottom: 12px; max-width: none; }
      .launch-toast { left: 12px; right: 12px; bottom: 12px; }
      .modal { padding: 16px; }
      .scan-modal { padding: 20px 16px; }
      .progress-wrap { width: 100%; }
      .progress-caption { text-align: left; }
    }

    .app-footer {
      max-width: 1460px;
      margin: 8px auto 0;
      padding: 16px 24px 26px;
      border-top: 1px solid var(--border);
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      font-size: 12.5px;
      color: var(--muted);
    }
    .footer-brand {
      display: inline-flex;
      align-items: center;
      gap: 8px;
    }
    .footer-dot {
      width: 6px;
      height: 6px;
      border-radius: 50%;
      background: var(--accent);
      opacity: 0.75;
    }
    .footer-author {
      display: inline-flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
    }
    .footer-author strong { color: var(--text); font-weight: 700; }
    .footer-links {
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }
    .footer-link {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 30px;
      height: 30px;
      padding: 0;
      border-radius: 8px;
      border: 1px solid var(--border-strong);
      background: var(--panel);
      color: var(--text);
      text-decoration: none;
      font-size: 14px;
      font-weight: 700;
      transition: all 0.16s ease;
    }
    .footer-link svg { width: 15px; height: 15px; fill: currentColor; display: block; }
    .footer-link.linkedin { color: #0a66c2; }
    [data-theme="dark"] .footer-link.linkedin { color: #60a5fa; }
    .footer-link:hover {
      border-color: var(--accent);
      color: var(--accent);
      background: rgba(59, 130, 246, 0.12);
      transform: translateY(-1px);
      box-shadow: 0 4px 12px rgba(59, 130, 246, 0.18);
    }
    @media (max-width: 560px) {
      .app-footer { padding: 14px 12px 24px; justify-content: center; text-align: center; }
      .footer-author { justify-content: center; }
    }
  </style>
</head>
<body>
  <header>
    <div class="header-inner">
      <div class="header-top">
        <div class="brand">
          <div class="logo">Δ</div>
          <div>
            <h1>
              Delta Test AI
              <span class="live-pill" title="Connected"><span class="live-dot"></span> Live</span>
              <span class="ver-pill">v1.4.2</span>
            </h1>
            <div class="meta-line" id="envMeta">Loading repository info...</div>
          </div>
        </div>
        <div class="header-right">
          <button type="button" id="securityBtn" class="sec-badge-btn" title="Security & Cloudflare Shield status">🛡️ Protected</button>
          <button type="button" id="themeToggleBtn" title="Switch Light / Dark mode">☀️ Light</button>
          <button type="button" id="quickSearchBtn" title="Focus search">Search <span class="kbd">⌘K</span></button>
          <button type="button" id="toggleSourcePanelBtn" title="Show/hide codebase source & commit scanner">Codebase Source</button>
        </div>
      </div>
      <div class="controls">
        <select id="recentCommits" title="Recent commits">
          <option value="">Select recent commit...</option>
        </select>
        <input id="shaInput" type="text" placeholder="Commit SHA or HEAD" size="18" />
        <button id="runBtn" class="cmd-btn">⚡ Generate &amp; Run Tests <span class="kbd">⌘R</span></button>
        <button id="refreshBtn" title="Refresh runs">Refresh <span class="kbd">R</span></button>
        <label style="font-size:12px; color:var(--muted); display:flex; align-items:center; gap:5px; margin-left:4px;">
          <input id="autoRefresh" type="checkbox" checked /> Live (5s)
        </label>
      </div>
    </div>
  </header>

  <main>
    <div id="statusBanner" class="banner"></div>

    <section class="source-card" id="sourceSection">
      <div class="source-header">
        <div style="display:flex; align-items:center; gap:10px; flex-wrap:wrap;">
          <strong style="font-size:14px;">Target Codebase Source</strong>
          <span class="badge source-local" id="activeSourceBadge">LOCAL</span>
          <span class="meta-line" id="activeSourceLabel" style="margin-top:0;">Loading...</span>
        </div>
        <div class="source-tabs">
          <button type="button" class="source-tab active" data-source-tab="github">GitHub URL</button>
          <button type="button" class="source-tab" data-source-tab="upload">Upload Folder / ZIP</button>
          <button type="button" class="source-tab" data-source-tab="local">Local Repo</button>
        </div>
      </div>

      <div class="source-body">
        <div class="source-pane active" data-source-pane="github">
          <input id="githubUrlInput" type="text" placeholder="https://github.com/owner/repo (or owner/repo)" />
          <input id="githubBranchInput" type="text" placeholder="Branch (optional)" style="max-width:165px;" />
          <input id="githubTokenInput" type="password" placeholder="GitHub Token (optional, private repos)" style="max-width:240px;" />
          <button type="button" id="connectGithubBtn" class="primary">Connect &amp; Scan Repo</button>
        </div>

        <div class="source-pane" data-source-pane="upload">
          <div class="upload-drop">
            <label class="file-btn primary" for="folderInput">
              Choose Project Folder
              <input id="folderInput" type="file" webkitdirectory directory multiple style="display:none;" />
            </label>
            <label class="file-btn" for="zipInput">
              Upload .zip Archive
              <input id="zipInput" type="file" accept=".zip" style="display:none;" />
            </label>
            <span class="upload-hint" id="uploadStatus">
              Upload a local project folder (with or without .git) or .zip archive. Heavy dirs (.venv, node_modules, __pycache__) are skipped automatically.
            </span>
          </div>
        </div>

        <div class="source-pane" data-source-pane="local">
          <span class="meta-line" id="localRepoPathText" style="flex:1; margin-top:0;">Local repo: -</span>
          <button type="button" id="useLocalBtn">Use Local Repo</button>
        </div>

        <div class="scan-bar" id="scanBar">
          <div class="scan-stats" id="scanStats">
            <span class="meta-line" style="margin-top:0;">Scanning repository...</span>
          </div>
          <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
            <select id="branchSelect" title="Switch repository branch" style="display:none; max-width:220px; white-space:nowrap;"></select>
            <button type="button" id="rescanBtn">Rescan / Sync</button>
            <button type="button" id="toggleExplorerBtn">Hide Commits</button>
          </div>
        </div>

        <div class="commit-explorer" id="commitExplorer">
          <div class="commit-toolbar">
            <div class="commit-toolbar-left">
              <input id="commitSearchInput" type="search" placeholder="Filter scanned commits by SHA, message, author, or .py file..." style="min-width:250px;" />
              <label style="font-size:12px; color:var(--muted); display:flex; align-items:center; gap:5px;">
                <input id="testableOnlyChk" type="checkbox" /> Testable Python only
              </label>
            </div>
            <div class="commit-toolbar-right">
              <button type="button" id="selectLatestTestableBtn">Select Latest Testable</button>
              <button type="button" id="selectLatest3Btn">Select Latest 3</button>
              <button type="button" id="clearSelectedBtn">Clear</button>
              <button type="button" id="runSelectedBtn" class="primary" disabled>Run Selected (0)</button>
            </div>
          </div>
          <div class="commit-list" id="commitList">
            <div class="empty">Connect a GitHub URL, upload a folder, or use a local repo to scan commits.</div>
          </div>
        </div>
      </div>
    </section>

    <section id="liveJobBox" class="live-job">
      <div class="live-top">
        <strong id="liveJobTitle">Running pipeline...</strong>
        <span class="meta-line" id="liveJobElapsed">0.0s</span>
      </div>
      <div class="pipe-progress-wrap">
        <div class="pipe-progress-head">
          <span id="pipeProgressLabel">Step 1 / 5</span>
          <span id="pipeProgressPct">0%</span>
        </div>
        <div class="pipe-progress-track">
          <div class="pipe-progress-fill" id="pipeProgressFill"></div>
        </div>
      </div>
      <div class="batch-pills" id="batchCommitPills" style="display:none;"></div>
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
      <div class="kpi"><div class="kpi-top"><div class="value" id="kpiTotal">0</div></div><div class="label">Commit Runs</div></div>
      <div class="kpi passed"><div class="kpi-top"><div class="value" id="kpiPassed">0</div><span class="kpi-sub-pill" id="kpiPassedPct" style="display:none;">+100%</span></div><div class="label">Suites Passed</div></div>
      <div class="kpi failed"><div class="kpi-top"><div class="value" id="kpiFailed">0</div></div><div class="label">Suites Failed</div></div>
      <div class="kpi skipped"><div class="kpi-top"><div class="value" id="kpiSkipped">0</div></div><div class="label">Skipped</div></div>
      <div class="kpi passed"><div class="kpi-top"><div class="value" id="kpiTests">0/0</div></div><div class="label" id="kpiTestsLabel">Unit Tests Passed</div></div>
      <div class="kpi repair"><div class="kpi-top"><div class="value" id="kpiRepaired">0/0</div></div><div class="label">Self-Repairs Won</div></div>
      <div class="kpi"><div class="kpi-top"><div class="value" id="kpiAvg">0s</div></div><div class="label">Avg Duration</div></div>
    </section>

    <section class="layout">
      <div class="card">
        <div class="card-header">
          <span>Run History</span>
          <div style="display:flex; gap:6px; align-items:center;">
            <button type="button" id="compareRunsBtn" title="Compare two historical runs" style="padding:4px 9px; font-size:11.5px;">Compare</button>
            <select id="statusFilter">
              <option value="all">All</option>
              <option value="passed">Passed</option>
              <option value="failed">Failed</option>
              <option value="skipped">Skipped</option>
              <option value="error">Error</option>
            </select>
          </div>
        </div>
        <div class="filter-bar" style="flex-wrap:wrap;">
          <input id="searchInput" type="search" placeholder="Filter by SHA or commit message..." />
          <select id="runScopeSelect" title="Run history scope" style="font-size:11.5px; padding:5px 8px;">
            <option value="all">All History</option>
            <option value="source">Current Source</option>
            <option value="session">This Session</option>
          </select>
        </div>
        <div class="run-list" id="runList">
          <div class="empty">Loading runs...</div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <span id="detailTitle" style="min-width:0; flex:1 1 220px; overflow-wrap:anywhere;">Select a run to inspect</span>
          <div style="display:flex; gap:8px; flex-wrap:wrap;">
            <button id="copyCodeBtn" style="display:none;">Copy Code <span class="kbd">⌘C</span></button>
            <button id="downloadCodeBtn" style="display:none;">Download .py <span class="kbd">⌘D</span></button>
            <button id="downloadReportBtn" class="primary" style="display:none;">Download Report</button>
            <button id="downloadSarifBtn" title="Download SARIF v2.1.0 security & test report" style="display:none;">SARIF</button>
            <button id="copyPrSummaryBtn" title="Copy Markdown summary for GitHub PR" style="display:none;">Copy PR Summary</button>
          </div>
        </div>
        <div class="detail-body" id="detailBody">
          <div class="empty">Choose a commit run on the left or click "Generate &amp; Run Tests" above.</div>
        </div>
      </div>
    </section>
  </main>

  <footer class="app-footer">
    <span class="footer-brand">
      <span class="footer-dot" aria-hidden="true"></span>
      <span>Delta Test AI · Autonomous Unit Test &amp; Security Verification</span>
    </span>
    <span class="footer-author">
      <span>Built by <strong>Uday</strong></span>
      <span class="footer-links">
        <a class="footer-link" href="https://uday-portfolio.base44.app/" target="_blank" rel="noopener noreferrer" title="Portfolio" aria-label="Portfolio">
          ↗
        </a>
        <a class="footer-link linkedin" href="https://www.linkedin.com/in/uday-teja-248664245/" target="_blank" rel="noopener noreferrer" title="LinkedIn" aria-label="LinkedIn">
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M19 3a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h14m-.5 15.5v-5.3a3.26 3.26 0 0 0-3.26-3.26c-.85 0-1.84.52-2.28 1.3v-1.11h-2.79v8.37h2.79v-4.93c0-.77.62-1.4 1.39-1.4a1.4 1.4 0 0 1 1.4 1.4v4.93h2.75M6.88 8.56a1.68 1.68 0 0 0 1.68-1.68c0-.93-.75-1.69-1.68-1.69a1.69 1.69 0 0 0-1.69 1.69c0 .93.76 1.68 1.69 1.68m1.39 9.94v-8.37H5.5v8.37h2.77z"/></svg>
        </a>
      </span>
    </span>
  </footer>

  <div id="centerOverlay" class="center-overlay" role="status" aria-live="polite">
    <div class="scan-modal">
      <div class="orbit-loader">
        <div class="orbit-ring"></div>
        <div class="orbit-ring inner"></div>
        <div class="orbit-core">Δ</div>
      </div>
      <h3 id="centerOverlayTitle">Connecting Repository...</h3>
      <p class="scan-sub" id="centerOverlaySub">Please wait while we scan branches and commits</p>
      <div class="scan-steps-mini" id="centerOverlaySteps">
        <div class="scan-mini-item active"><span class="scan-mini-dot"></span><span>1. Connecting to repository source</span></div>
        <div class="scan-mini-item"><span class="scan-mini-dot"></span><span>2. Indexing files &amp; Python modules</span></div>
        <div class="scan-mini-item"><span class="scan-mini-dot"></span><span>3. Scanning commit history</span></div>
      </div>
      <div class="shimmer-bar"><div class="shimmer-bar-fill"></div></div>
      <div class="meta-line" id="centerOverlayElapsed" style="margin-top:10px;">0.0s</div>
    </div>
  </div>

  <div id="launchToast" class="launch-toast" role="status" aria-live="polite">
    <span class="launch-spinner"></span>
    <span id="launchToastText">Starting 5-step unit test pipeline...</span>
  </div>

  <div id="compareModal" class="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="compareModalTitle">
    <div class="modal" style="max-width:580px;">
      <h3 id="compareModalTitle">Compare Two Historical Runs</h3>
      <p>Select a baseline run and a target run to inspect regressions, newly fixed tests, coverage delta, and duration delta.</p>
      <div style="display:grid; grid-template-columns:1fr 1fr; gap:10px; margin-bottom:12px;">
        <div><label style="font-size:11px; color:var(--muted); display:block; margin-bottom:4px;">Baseline Run</label><select id="cmpBaseSelect" style="width:100%;"></select></div>
        <div><label style="font-size:11px; color:var(--muted); display:block; margin-bottom:4px;">Target Run</label><select id="cmpTargetSelect" style="width:100%;"></select></div>
      </div>
      <div id="cmpResultBox" style="margin-bottom:12px;"></div>
      <div style="display:flex; justify-content:flex-end; gap:8px;">
        <button type="button" id="closeCompareModalBtn">Close</button>
        <button type="button" id="runCompareBtn" class="primary">Compare Runs</button>
      </div>
    </div>
  </div>

  <div id="toastStack" class="toast-stack" aria-live="polite"></div>

  <div id="confirmModal" class="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="confirmModalTitle">
    <div class="modal">
      <div class="confirm-icon" id="confirmModalIcon">⚡</div>
      <h3 id="confirmModalTitle">Confirm Action</h3>
      <p id="confirmModalDesc">Are you sure you want to proceed?</p>
      <div id="confirmModalChips" class="file-chips" style="margin-bottom:14px;"></div>
      <div style="display:flex; justify-content:flex-end; gap:8px;">
        <button type="button" id="confirmCancelBtn">Cancel</button>
        <button type="button" id="confirmOkBtn" class="primary">Confirm</button>
      </div>
    </div>
  </div>

  <div id="securityModal" class="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="securityModalTitle">
    <div class="modal" style="max-width:540px;">
      <h3 id="securityModalTitle">🛡️ Application &amp; Cloudflare Security</h3>
      <p>Built-in edge, header, rate-limit, CSRF, and Docker sandbox protections active on this server.</p>
      <div id="securityRows" class="sec-grid">
        <div class="empty">Loading security status...</div>
      </div>
      <div id="apiTokenGateBox" style="margin-bottom:14px; display:none;">
        <label style="display:block; font-size:12px; color:var(--muted); margin-bottom:6px;">
          Dashboard Access Token (sent as X-API-Key header)
        </label>
        <div style="display:flex; gap:8px;">
          <input id="accessTokenInput" type="password" placeholder="Enter dashboard access token..." style="flex:1;" />
          <button type="button" id="saveTokenBtn" class="primary">Save Token</button>
        </div>
      </div>
      <div style="display:flex; justify-content:flex-end; gap:8px;">
        <button type="button" id="closeSecurityModalBtn">Close</button>
      </div>
    </div>
  </div>

  <div id="reportModal" class="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="reportModalTitle">
    <div class="modal">
      <h3 id="reportModalTitle">Download Unit Test Report</h3>
      <p id="reportModalDesc">Choose a formatted report format to download:</p>
      <div class="format-grid">
        <button type="button" id="downloadDocxBtn" class="format-opt">
          <span class="fmt-title">Word Document (.docx)</span>
          <span class="fmt-desc">Formatted Word report with aligned tables, KPI summary, test cases &amp; code.</span>
        </button>
        <button type="button" id="downloadPdfBtn" class="format-opt">
          <span class="fmt-title">PDF Document (.pdf)</span>
          <span class="fmt-desc">Print-ready paginated PDF with aligned columns, status badge &amp; test breakdown.</span>
        </button>
      </div>
      <label style="font-size:12.5px; color:var(--muted); display:flex; align-items:center; gap:7px; margin-bottom:14px;">
        <input id="includeCodeReportChk" type="checkbox" checked /> Include generated pytest source code appendix
      </label>
      <div style="display:flex; justify-content:flex-end; gap:8px;">
        <button type="button" id="closeReportModalBtn">Cancel</button>
      </div>
    </div>
  </div>

  <script>
    const state = {
      runs: [],
      selectedRunId: null,
      activeTab: 'tests',
      currentDetail: null,
      diffCache: {},
      activeJobId: null,
      jobPollTimer: null,
      activeSource: null,
      scanData: null,
      selectedCommits: new Set(),
      explorerVisible: true,
      runScope: 'all',
      sessionRunIds: new Set(),
      tcStatusFilter: 'all',
      tcSearch: '',
      lastJobCompletedCount: 0,
      overlayTimer: null,
      overlayStart: 0,
      toastTimer: null,
    };

    function showCenterOverlay(title, subtitle, stepLabels) {
      const el = document.getElementById('centerOverlay');
      document.getElementById('centerOverlayTitle').textContent = title;
      document.getElementById('centerOverlaySub').textContent = subtitle;
      const stepsBox = document.getElementById('centerOverlaySteps');
      const labels = stepLabels || [
        '1. Connecting to repository source',
        '2. Indexing files & Python modules',
        '3. Scanning commit history',
      ];
      stepsBox.innerHTML = labels.map((lbl, i) =>
        `<div class="scan-mini-item ${i === 0 ? 'active' : ''}"><span class="scan-mini-dot"></span><span>${escapeHtml(lbl)}</span></div>`
      ).join('');
      state.overlayStart = performance.now();
      document.getElementById('centerOverlayElapsed').textContent = '0.0s';
      el.classList.add('show');

      if (state.overlayTimer) clearInterval(state.overlayTimer);
      state.overlayTimer = setInterval(() => {
        const elapsed = (performance.now() - state.overlayStart) / 1000;
        document.getElementById('centerOverlayElapsed').textContent = `${elapsed.toFixed(1)}s`;
        const items = stepsBox.querySelectorAll('.scan-mini-item');
        const activeIdx = Math.min(items.length - 1, Math.floor(elapsed / 0.9));
        items.forEach((item, idx) => {
          item.classList.toggle('done', idx < activeIdx);
          item.classList.toggle('active', idx === activeIdx);
        });
      }, 100);
    }

    function hideCenterOverlay() {
      if (state.overlayTimer) {
        clearInterval(state.overlayTimer);
        state.overlayTimer = null;
      }
      document.getElementById('centerOverlay').classList.remove('show');
    }

    function applyTheme(theme) {
      const next = theme === 'light' ? 'light' : 'dark';
      document.documentElement.setAttribute('data-theme', next);
      try { localStorage.setItem('deltatest_theme', next); } catch (_) {}
      const btn = document.getElementById('themeToggleBtn');
      if (btn) btn.textContent = next === 'light' ? '🌙 Dark' : '☀️ Light';
    }

    function initTheme() {
      let saved = 'dark';
      try { saved = localStorage.getItem('deltatest_theme') || 'dark'; } catch (_) {}
      applyTheme(saved);
    }

    function showActionPopup(title, detail = '', kind = 'info') {
      const stack = document.getElementById('toastStack');
      if (!stack) return;
      const icons = { success: '✓', warn: '⚠️', error: '✕', info: '⚡' };
      const toast = document.createElement('div');
      toast.className = `toast-popup ${kind}`;
      toast.innerHTML = `
        <span class="toast-icon">${icons[kind] || '⚡'}</span>
        <div>
          <div class="toast-title">${escapeHtml(title)}</div>
          ${detail ? `<div class="toast-detail">${escapeHtml(detail)}</div>` : ''}
        </div>
        <div class="toast-bar"></div>
      `;
      stack.appendChild(toast);
      while (stack.children.length > 4) {
        stack.removeChild(stack.firstElementChild);
      }
      setTimeout(() => {
        toast.classList.add('closing');
        setTimeout(() => toast.remove(), 220);
      }, 2800);
    }

    let _confirmResolver = null;
    function askConfirm({ icon = '⚡', title, message, chips = [], confirmLabel = 'Confirm', onConfirm = null, onCancel = null }) {
      const modal = document.getElementById('confirmModal');
      document.getElementById('confirmModalIcon').textContent = icon;
      document.getElementById('confirmModalTitle').textContent = title;
      document.getElementById('confirmModalDesc').textContent = message;
      document.getElementById('confirmOkBtn').textContent = confirmLabel;
      document.getElementById('confirmModalChips').innerHTML =
        (chips || []).map(c => `<span class="chip">${escapeHtml(c)}</span>`).join('');
      modal.classList.add('show');

      return new Promise(resolve => {
        _confirmResolver = async (accepted) => {
          modal.classList.remove('show');
          _confirmResolver = null;
          if (accepted) {
            if (typeof onConfirm === 'function') await onConfirm();
          } else {
            if (typeof onCancel === 'function') onCancel();
          }
          resolve(accepted);
        };
      });
    }

    document.addEventListener('click', (e) => {
      const target = e.target.closest('button, .tc-pill, .tab-btn, .source-tab, .file-btn');
      if (!target) return;
      target.classList.remove('click-pop');
      void target.offsetWidth;
      target.classList.add('click-pop');
    });

    function showLaunchToast(text, durationMs = 2000) {
      const el = document.getElementById('launchToast');
      document.getElementById('launchToastText').textContent = text;
      el.classList.add('show');
      if (state.toastTimer) clearTimeout(state.toastTimer);
      state.toastTimer = setTimeout(() => {
        el.classList.remove('show');
      }, durationMs);
    }

    function resetDashboardToZero(titleText, bodyHtml) {
      state.sessionRunIds.clear();
      state.selectedRunId = null;
      state.currentDetail = null;
      state.tcStatusFilter = 'all';
      state.tcSearch = '';
      updateKpis([], true);
      renderRunList();
      document.getElementById('detailTitle').textContent = titleText;
      document.getElementById('copyCodeBtn').style.display = 'none';
      document.getElementById('downloadCodeBtn').style.display = 'none';
      document.getElementById('downloadReportBtn').style.display = 'none';
      document.getElementById('detailBody').innerHTML = bodyHtml;
    }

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

    async function fetchJson(url, options = {}) {
      let token = '';
      try { token = localStorage.getItem('deltatest_api_token') || ''; } catch (_) {}
      const mergedOpts = { ...options };
      const extraHeaders = { ...(options.headers || {}) };
      if (token) extraHeaders['X-API-Key'] = token;
      if (state.turnstileToken && String(options.method || 'GET').toUpperCase() === 'POST') {
        extraHeaders['X-Turnstile-Token'] = state.turnstileToken;
      }
      if (Object.keys(extraHeaders).length) mergedOpts.headers = extraHeaders;
      const resp = await fetch(url, mergedOpts);
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      return data;
    }

    async function loadHealthAndCommits() {
      try {
        const health = await fetchJson('/api/health');
        const srcLabel = (health.source && health.source.label) || health.repo;
        document.getElementById('envMeta').textContent =
          `source: ${srcLabel}  |  sandbox: ${health.sandbox_image}`;
        if (health.local_repo) {
          document.getElementById('localRepoPathText').textContent = `Local repo: ${health.local_repo}`;
        }
        if (health.auth_required) {
          document.getElementById('apiTokenGateBox').style.display = 'block';
          let savedTok = '';
          try { savedTok = localStorage.getItem('deltatest_api_token') || ''; } catch (_) {}
          if (!savedTok) openSecurityModal();
        }
        if (health.turnstile_site_key && !document.getElementById('cfTurnstileScript')) {
          let holder = document.getElementById('turnstileWidgetBox');
          if (!holder) {
            holder = document.createElement('div');
            holder.id = 'turnstileWidgetBox';
            holder.style.marginTop = '8px';
            document.getElementById('statusBanner').parentElement.insertBefore(holder, document.getElementById('statusBanner'));
          }
          const sc = document.createElement('script');
          sc.id = 'cfTurnstileScript';
          sc.src = 'https://challenges.cloudflare.com/turnstile/v0/api.js';
          sc.async = true;
          sc.defer = true;
          window.onDeltaTurnstileSuccess = (tok) => { state.turnstileToken = tok; };
          holder.innerHTML = `<div class="cf-turnstile" data-sitekey="${escapeHtml(health.turnstile_site_key)}" data-callback="onDeltaTurnstileSuccess"></div>`;
          document.head.appendChild(sc);
        }
      } catch (err) {
        document.getElementById('envMeta').textContent = `Error: ${err.message}`;
      }
      try {
        const sourcePayload = await fetchJson('/api/source');
        applySourceAndScan(sourcePayload, { resetSession: false });
      } catch (_) {
        try {
          const data = await fetchJson('/api/commits');
          populateRecentCommits(data.commits || []);
        } catch (_) {}
      }
    }

    function populateRecentCommits(commits) {
      const sel = document.getElementById('recentCommits');
      sel.innerHTML = '<option value="">Select recent commit...</option>';
      for (const c of commits || []) {
        const opt = document.createElement('option');
        opt.value = c.short_sha;
        opt.textContent = `${c.short_sha} — ${(c.message || '').slice(0, 52)}`;
        sel.appendChild(opt);
      }
    }

    function applySourceAndScan(payload, opts = {}) {
      const resetSession = Boolean(opts.resetSession);
      const src = payload.source || null;
      const scan = payload.scan || null;
      state.activeSource = src;
      state.scanData = scan;
      state.selectedCommits.clear();
      state.diffCache = {};

      if (src) {
        const badge = document.getElementById('activeSourceBadge');
        badge.className = `badge source-${src.source_type || 'local'}`;
        badge.textContent = String(src.source_type || 'local').toUpperCase();
        const labelEl = document.getElementById('activeSourceLabel');
        if (src.repo_url) {
          labelEl.innerHTML = `<a href="${escapeHtml(src.repo_url)}" target="_blank" rel="noopener" style="color:#93c5fd; text-decoration:none;">${escapeHtml(src.label)}</a>`;
        } else {
          labelEl.textContent = src.label || src.repo_path || '-';
        }
        const metaText = document.getElementById('envMeta').textContent;
        const parts = metaText.split('|');
        if (parts.length >= 2) {
          parts[0] = `source: ${src.label || src.repo_path}  `;
          document.getElementById('envMeta').textContent = parts.join('|');
        }
      }

      const branchSel = document.getElementById('branchSelect');
      if (scan && Array.isArray(scan.branches) && scan.branches.length > 0) {
        branchSel.style.display = 'inline-block';
        branchSel.innerHTML = '';
        for (const br of scan.branches) {
          const opt = document.createElement('option');
          opt.value = br;
          opt.textContent = `branch: ${br}`;
          if (scan.branch === br) opt.selected = true;
          branchSel.appendChild(opt);
        }
        state.lastBranch = branchSel.value;
      } else {
        branchSel.style.display = 'none';
        state.lastBranch = '';
      }

      const statsEl = document.getElementById('scanStats');
      if (payload.scan_error) {
        statsEl.innerHTML = `<span class="badge error">Scan Warning</span><span class="meta-line" style="margin-top:0;">${escapeHtml(payload.scan_error)}</span>`;
      } else if (scan) {
        const fs = scan.files_summary || {};
        const pyCount = Number(fs.python_files ?? 0);
        const chips = [
          `<span class="chip">${escapeHtml(scan.total_commits)} commit(s)</span>`,
          `<span class="chip">${escapeHtml(pyCount)} Python source file(s)</span>`,
          `<span class="chip">${escapeHtml(fs.test_files ?? 0)} existing test file(s)</span>`,
        ];
        if (pyCount === 0) chips.push('<span class="badge skipped">No Python source files (non-Python repo)</span>');
        if (fs.has_requirements) chips.push('<span class="chip">requirements.txt</span>');
        if (fs.has_pyproject) chips.push('<span class="chip">pyproject.toml</span>');
        if (src && !src.has_git_history) chips.push('<span class="chip">Snapshot commit (no .git history)</span>');
        statsEl.innerHTML = chips.join('');
      }

      populateRecentCommits((scan && scan.commits) || []);
      renderScannedCommits();

      if (resetSession && src) {
        document.getElementById('shaInput').value = '';
        document.getElementById('liveJobBox').classList.remove('show');
        state.runScope = 'session';
        const scopeSel = document.getElementById('runScopeSelect');
        if (scopeSel) scopeSel.value = 'session';
        resetDashboardToZero(
          `Ready: ${src.label || 'Repository'}`,
          `<div class="empty">Repository scanned! Select commit(s) above and click <strong>Run Selected</strong> or <strong>Generate &amp; Run Tests</strong> to start a fresh test run.</div>`
        );
      }
    }

    function updateSelectedCountUi() {
      const btn = document.getElementById('runSelectedBtn');
      const count = state.selectedCommits.size;
      btn.textContent = `Run Selected (${count})`;
      btn.disabled = count === 0 || Boolean(state.activeJobId);
    }

    function renderScannedCommits() {
      const listEl = document.getElementById('commitList');
      const commits = (state.scanData && state.scanData.commits) || [];
      if (!commits.length) {
        listEl.innerHTML = '<div class="empty">No commits found in the active repository.</div>';
        updateSelectedCountUi();
        return;
      }

      const q = document.getElementById('commitSearchInput').value.trim().toLowerCase();
      const testableOnly = document.getElementById('testableOnlyChk').checked;
      const filtered = commits.filter(c => {
        if (testableOnly && !c.is_testable) return false;
        if (!q) return true;
        const hay = [
          c.short_sha,
          c.sha,
          c.message,
          c.author,
          ...(c.testable_files || []),
        ].join(' ').toLowerCase();
        return hay.includes(q);
      });

      if (!filtered.length) {
        listEl.innerHTML = '<div class="empty">No scanned commits match the current filter.</div>';
        updateSelectedCountUi();
        return;
      }

      listEl.innerHTML = '';
      for (const c of filtered) {
        const row = document.createElement('div');
        row.className = 'commit-row';
        const checked = state.selectedCommits.has(c.sha) ? 'checked' : '';
        const pyCount = (c.testable_files || []).length;
        const pyTitle = (c.testable_files || []).join(', ');
        const tagHtml = c.is_testable
          ? `<span class="badge passed" title="${escapeHtml(pyTitle)}">${pyCount} .py</span>`
          : `<span class="badge skipped" title="No testable Python changes">Non-Python</span>`;
        const tsShort = (c.timestamp || '').replace('T', ' ').slice(0, 16);

        row.innerHTML = `
          <input type="checkbox" class="commit-chk" data-sha="${escapeHtml(c.sha)}" ${checked} />
          <button type="button" class="sha use-sha-btn" style="padding:3px 7px; font-size:11.5px;" title="Use ${escapeHtml(c.sha)}">${escapeHtml(c.short_sha)}</button>
          <div class="commit-msg" title="${escapeHtml(c.message)}">${escapeHtml(c.message || '(no message)')}</div>
          <div>${tagHtml}</div>
          <div class="commit-meta">${escapeHtml(c.author || '')}${tsShort ? ' · ' + escapeHtml(tsShort) : ''}</div>
        `;
        row.querySelector('.commit-chk').onchange = (ev) => {
          if (ev.target.checked) state.selectedCommits.add(c.sha);
          else state.selectedCommits.delete(c.sha);
          updateSelectedCountUi();
        };
        row.querySelector('.use-sha-btn').onclick = () => {
          document.getElementById('shaInput').value = c.short_sha;
          if (!state.selectedCommits.has(c.sha)) {
            state.selectedCommits.add(c.sha);
            row.querySelector('.commit-chk').checked = true;
            updateSelectedCountUi();
          }
        };
        listEl.appendChild(row);
      }
      updateSelectedCountUi();
    }

    function arrayBufferToBase64(buffer) {
      const bytes = new Uint8Array(buffer);
      let binary = '';
      const chunkSize = 0x8000;
      for (let i = 0; i < bytes.length; i += chunkSize) {
        binary += String.fromCharCode.apply(null, bytes.subarray(i, i + chunkSize));
      }
      return btoa(binary);
    }

    function getSourceScopedRuns() {
      if (state.runScope === 'session') {
        return state.runs.filter(r => state.sessionRunIds.has(r.run_id));
      }
      if (state.runScope === 'source' && state.activeSource) {
        const activeLabel = state.activeSource.label || '';
        const activeUrl = state.activeSource.repo_url || '';
        const activeType = state.activeSource.source_type || 'local';
        return state.runs.filter(r => {
          if (activeType === 'local') {
            return !r.source_type || r.source_type === 'local';
          }
          if (activeUrl && r.repo_url) return r.repo_url === activeUrl;
          return r.source_label === activeLabel;
        });
      }
      return state.runs;
    }

    function updateKpis(runs, animate = false) {
      let passed = 0, failed = 0, skipped = 0, repPassed = 0, repTotal = 0;
      let totalUnit = 0, passedUnit = 0;
      const durations = [];
      for (const r of runs) {
        const st = String(r.status || '').toLowerCase();
        if (st === 'passed') passed += 1;
        else if (st === 'failed') failed += 1;
        else if (st === 'skipped') skipped += 1;
        if (r.repair_attempted) {
          repTotal += 1;
          if (st === 'passed') repPassed += 1;
        }
        if (typeof r.duration_seconds === 'number') durations.push(r.duration_seconds);
        const pt = r.parsed_tests || {};
        totalUnit += Number(pt.total || 0);
        passedUnit += Number((pt.counts && pt.counts.passed) || 0);
      }
      const avg = durations.length ? (durations.reduce((a, b) => a + b, 0) / durations.length).toFixed(2) : 0;
      const suitePassPct = runs.length ? Math.round((passed / runs.length) * 100) : 0;
      const unitPassPct = totalUnit > 0 ? ((passedUnit / totalUnit) * 100).toFixed(1) : null;
      document.getElementById('kpiTotal').textContent = runs.length;
      document.getElementById('kpiPassed').textContent = passed;
      const pctPill = document.getElementById('kpiPassedPct');
      if (pctPill) {
        if (runs.length > 0 && passed > 0) {
          pctPill.style.display = 'inline-block';
          pctPill.textContent = `+${suitePassPct}%`;
        } else {
          pctPill.style.display = 'none';
        }
      }
      document.getElementById('kpiFailed').textContent = failed;
      document.getElementById('kpiSkipped').textContent = skipped;
      document.getElementById('kpiTests').textContent = `${passedUnit}/${totalUnit}`;
      const unitLabel = document.getElementById('kpiTestsLabel');
      if (unitLabel) {
        unitLabel.textContent = unitPassPct !== null ? `Unit Tests Passed (${unitPassPct}%)` : 'Unit Tests Passed';
      }
      document.getElementById('kpiRepaired').textContent = `${repPassed}/${repTotal}`;
      document.getElementById('kpiAvg').textContent = `${avg}s`;
      if (animate) {
        document.querySelectorAll('.kpi').forEach(el => {
          el.classList.remove('pop-reset');
          void el.offsetWidth;
          el.classList.add('pop-reset');
        });
      }
    }

    async function refreshRunsAndKpis(preserveSelection = true) {
      const scoped = getSourceScopedRuns();
      updateKpis(scoped, !preserveSelection);
      renderRunList();
      if (scoped.length > 0) {
        const exists = preserveSelection && scoped.some(r => r.run_id === state.selectedRunId);
        const targetId = exists ? state.selectedRunId : scoped[0].run_id;
        if (targetId !== state.selectedRunId || !state.currentDetail) {
          await selectRun(targetId);
        }
      } else {
        state.selectedRunId = null;
        state.currentDetail = null;
        document.getElementById('detailTitle').textContent =
          state.runScope === 'session' ? 'Ready for fresh test run' : 'No runs yet for this source';
        document.getElementById('copyCodeBtn').style.display = 'none';
        document.getElementById('downloadCodeBtn').style.display = 'none';
        document.getElementById('downloadReportBtn').style.display = 'none';
        const srcLabel = (state.activeSource && state.activeSource.label) || 'the active repository';
        document.getElementById('detailBody').innerHTML = state.activeJobId
          ? `<div class="empty">Running 5-step pipeline for <strong>${escapeHtml(srcLabel)}</strong>... Dynamic test results will appear here automatically.</div>`
          : `<div class="empty">No runs in current view for <strong>${escapeHtml(srcLabel)}</strong>. Select commits above to run tests, or switch the filter to <strong>All History</strong>.</div>`;
      }
    }

    async function loadRuns(preserveSelection = true) {
      try {
        const data = await fetchJson('/api/runs');
        state.runs = data.runs || [];
        await refreshRunsAndKpis(preserveSelection);
      } catch (err) {
        showBanner(`Failed to load runs: ${err.message}`);
      }
    }

    function renderRunList() {
      const filter = document.getElementById('statusFilter').value;
      const q = document.getElementById('searchInput').value.trim().toLowerCase();
      const list = document.getElementById('runList');
      const scoped = getSourceScopedRuns();
      const filtered = scoped.filter(r => {
        if (filter !== 'all' && r.status !== filter) return false;
        if (q) {
          const hay = `${r.short_sha} ${r.commit_sha} ${r.commit_message} ${r.source_label || ''}`.toLowerCase();
          if (!hay.includes(q)) return false;
        }
        return true;
      });

      if (filtered.length === 0) {
        list.innerHTML = state.runScope !== 'all'
          ? '<div class="empty">No runs in this scope yet. Switch dropdown to "All History" to view past runs.</div>'
          : '<div class="empty">No matching runs found.</div>';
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
        const srcTag = r.source_label ? ` · ${escapeHtml(r.source_label)}` : '';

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
            <span>${escapeHtml((r.timestamp || '').replace('T', ' ').slice(0, 19))} UTC${srcTag}</span>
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

    function resolveCaseTargetFile(testName, targetFiles, fallbackFile) {
      const files = Array.isArray(targetFiles) ? targetFiles.filter(Boolean) : [];
      if (!files.length) return fallbackFile || '';
      if (files.length === 1) return files[0];
      const lowerName = String(testName || '').toLowerCase();
      const matched = files.find(f => {
        const base = f.split('/').pop().split('.')[0].toLowerCase();
        return base && lowerName.includes(base);
      });
      return matched || `${files[0]} (+${files.length - 1} more)`;
    }

    function explainRunOutcome(d, pt, counts, testsGen, testsExec, collErrs) {
      const combined = `${d.stdout || ''}\n${d.stderr || ''}\n${d.error || ''}`;
      const modMatch = combined.match(/No module named ['"]([^'"]+)['"]/i);
      const depInfo = d.dependency_report || {};
      const passed = counts.passed || 0;
      const failed = counts.failed || 0;

      if (modMatch || d.failure_category === 'dependency_installation_failure' || (depInfo.status === 'failed' && collErrs > 0)) {
        const missingPkg = modMatch ? modMatch[1] : 'a required package';
        return {
          badgeText: 'SETUP NEEDED',
          headline: `Missing Library: '${missingPkg}'`,
          summary: `AI wrote ${testsGen} test(s) for your code, but Python stopped before running them because '${missingPkg}' is not installed here.`,
          tip: `Tip for fixing: Add '${missingPkg}' to your requirements.txt (or check if your pip install had an error) and run again. Click "Failure / Collection Traceback" below to see the exact import line.`,
          tipKind: 'warn',
        };
      }
      if (collErrs > 0 && testsExec === 0) {
        return {
          badgeText: 'COULD NOT START',
          headline: `Tests Could Not Load (${collErrs} setup error)`,
          summary: `AI generated ${testsGen} test(s), but an import or syntax problem prevented pytest from starting the run.`,
          tip: `Tip: Open the red traceback box below to see which file or import failed to load.`,
          tipKind: 'warn',
        };
      }
      if (testsExec > 0 && failed === 0) {
        return {
          badgeText: 'ALL PASSED',
          headline: `All ${passed} Test${passed === 1 ? '' : 's'} Passed (100%)`,
          summary: `Every test ran cleanly against your commit's code with zero failures.`,
          tip: '',
          tipKind: '',
        };
      }
      if (testsExec > 0 && failed > 0) {
        return {
          badgeText: `${failed} FAILED`,
          headline: `${failed} of ${testsExec} Tests Found an Issue`,
          summary: `${passed} test(s) passed and ${failed} failed. This usually means the code returned a different result than the test expected.`,
          tip: `Tip: Check the red failure details below or click Download Report to inspect expected vs actual values.`,
          tipKind: 'warn',
        };
      }
      return {
        badgeText: String(d.status || 'INFO').toUpperCase(),
        headline: d.status === 'skipped' ? 'No Code Changes to Test' : 'No Tests Executed',
        summary: d.skip_reason || d.error || `Evaluated commit ${d.short_sha}.`,
        tip: '',
        tipKind: '',
      };
    }

    function renderTestCasesTable(cases, targetFiles) {
      const q = state.tcSearch.trim().toLowerCase();
      const filtered = cases.filter(c => {
        const displayFile = resolveCaseTargetFile(c.name, targetFiles, c.file);
        if (state.tcStatusFilter !== 'all') {
          if (state.tcStatusFilter === 'failed') {
            if (c.status !== 'failed' && c.status !== 'error') return false;
          } else if (c.status !== state.tcStatusFilter) {
            return false;
          }
        }
        if (q) {
          const hay = `${c.name} ${displayFile} ${c.status}`.toLowerCase();
          if (!hay.includes(q)) return false;
        }
        return true;
      });
      if (!filtered.length) {
        return '<div class="empty">No unit test cases match the selected filter.</div>';
      }
      return `
        <div class="test-table">
          ${filtered.map(c => {
            const st = String(c.status || '').toLowerCase();
            const isCollErr = String(c.name || '').startsWith('Collection error:');
            const glyph = st === 'passed' ? '✓' : st === 'skipped' ? '—' : '✕';
            const displayFile = resolveCaseTargetFile(c.name, targetFiles, c.file);
            const titleTxt = isCollErr ? 'Could not start tests (Import / Library Problem)' : prettifyTestName(c.name);
            const subTxt = isCollErr ? 'Pytest stopped while loading the test file — see red traceback below' : c.name;
            const badgeTxt = isCollErr ? 'setup error' : st;
            return `
              <details class="tc-details">
                <summary>
                  <span class="tc-icon ${escapeHtml(st)}">${glyph}</span>
                  <div class="tc-main">
                    <div class="tc-title">${escapeHtml(titleTxt)}</div>
                    <div class="tc-subfn">${escapeHtml(subTxt)}</div>
                  </div>
                  <div class="col-file" title="${escapeHtml(displayFile)}">${escapeHtml(displayFile)}</div>
                  <div><span class="badge ${escapeHtml(st)}">${escapeHtml(badgeTxt)}</span></div>
                  <span class="col-chev">⌄</span>
                </summary>
                <div class="tc-expand-body">
                  <div><strong style="color:var(--text);">Target File:</strong> <code>${escapeHtml(displayFile || '-')}</code></div>
                  <div><strong style="color:var(--text);">Test ID:</strong> <code>${escapeHtml(c.nodeid || c.name)}</code></div>
                  <div><strong style="color:var(--text);">What happened:</strong> ${isCollErr ? 'A required package or import failed while loading this test suite.' : `Test finished with status ${escapeHtml(st.toUpperCase())}.`}</div>
                </div>
              </details>
            `;
          }).join('')}
        </div>
      `;
    }

    function renderTestCasesTab(d) {
      const pt = d.parsed_tests || {};
      const cases = pt.cases || [];
      const counts = pt.counts || {};
      const total = pt.total || 0;
      const passed = counts.passed || 0;
      const failed = (counts.failed || 0) + (counts.error || 0);
      const skippedCount = counts.skipped || 0;
      const testsGen = d.tests_generated_count || pt.tests_generated || total;
      const testsCol = pt.tests_collected !== undefined ? pt.tests_collected : total;
      const testsExec = pt.tests_executed !== undefined ? pt.tests_executed : (passed + failed + skippedCount);
      const collErrs = pt.collection_errors || 0;
      const execStatus = d.execution_status || pt.execution_status || String(d.status || '').toUpperCase();
      const failureCat = d.failure_category && d.failure_category !== 'none' ? d.failure_category : '';
      const depInfo = d.dependency_report || {};
      const depLabel = depInfo.package_manager && depInfo.package_manager !== 'none'
        ? `${depInfo.package_manager} (${depInfo.status || 'none'})`
        : 'none';
      const covInfo = d.coverage_report || {};
      const covLabel = covInfo.measured
        ? `${covInfo.line_coverage_pct}% (${covInfo.covered_lines}/${covInfo.num_statements} lines)`
        : 'Not measured';
      const passPct = testsExec > 0 ? Math.round((passed / testsExec) * 100) : 0;
      const failPct = testsExec > 0 ? Math.round((failed / testsExec) * 100) : 0;

      const verdict = explainRunOutcome(d, pt, counts, testsGen, testsExec, collErrs);
      const depStatusText = depInfo.status === 'installed' ? 'Installed' : depInfo.status === 'cached' ? 'Ready (Cached)' : depInfo.status === 'failed' ? 'Failed' : 'Not Needed';
      const depSubText = depInfo.status === 'failed' ? 'Package install error' : depInfo.package_manager && depInfo.package_manager !== 'none' ? `Via ${depInfo.package_manager}` : 'No extra libs';
      const covShort = covInfo.measured ? `${covInfo.line_coverage_pct}%` : '—';
      const covSub = covInfo.measured ? `${covInfo.covered_lines}/${covInfo.num_statements} lines` : 'Measured on pass';

      const stagesDrawer = (d.lifecycle_stages && d.lifecycle_stages.length)
        ? `<details class="meta-drawer" style="margin-top:12px;">
            <summary><span>How This Run Progressed (${d.lifecycle_stages.length} steps)</span><span style="font-size:11px; color:var(--muted);">Click to inspect</span></summary>
            <div style="display:flex; flex-wrap:wrap; gap:6px; margin-top:10px;">${d.lifecycle_stages.map(s =>
              `<span class="badge ${s.status === 'passed' ? 'passed' : s.status === 'failed' ? 'failed' : 'skipped'}" title="${escapeHtml(s.detail || '')}">${escapeHtml(s.step)}. ${escapeHtml(s.name)} (${escapeHtml(s.duration_seconds)}s)</span>`
            ).join('')}</div>
          </details>`
        : '';

      const summaryHtml = `
        <div class="verdict-hero ${escapeHtml(d.status)}">
          <div style="flex:1 1 320px; min-width:0;">
            <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
              <span class="badge ${escapeHtml(d.status)}">${escapeHtml(verdict.badgeText)}</span>
              ${d.security_status ? `<span class="badge ${d.security_status === 'clean' ? 'passed' : 'skipped'}">${d.security_status === 'clean' ? '🛡️ Security Clean' : `⚠️ ${(d.security_findings || []).length} Security Alert(s)`}</span>` : ''}
            </div>
            <div class="verdict-title">${escapeHtml(verdict.headline)}</div>
            <div class="verdict-sub">${escapeHtml(verdict.summary)}</div>
            ${verdict.tip ? `<div class="guide-tip ${escapeHtml(verdict.tipKind)}">${escapeHtml(verdict.tip)}</div>` : ''}
          </div>
          <div class="progress-wrap">
            <div class="progress-bar">
              <div class="progress-pass" style="width:${passPct}%"></div>
              <div class="progress-fail" style="width:${failPct}%"></div>
            </div>
            <div class="progress-caption">${passed} passed · ${failed} failed · ${skippedCount} skipped</div>
          </div>
        </div>
        <div class="mini-stats">
          <div class="mini-stat"><div class="mk">Tests Ran</div><div class="mv">${testsExec} of ${testsGen}</div><div class="ms">${testsGen > testsExec ? `${testsGen - testsExec} waiting / blocked` : 'All generated ran'}</div></div>
          <div class="mini-stat"><div class="mk">Code Covered</div><div class="mv">${escapeHtml(covShort)}</div><div class="ms">${escapeHtml(covSub)}</div></div>
          <div class="mini-stat"><div class="mk">Packages</div><div class="mv">${escapeHtml(depStatusText)}</div><div class="ms">${escapeHtml(depSubText)}</div></div>
          <div class="mini-stat"><div class="mk">Time Taken</div><div class="mv">${escapeHtml(d.duration_seconds)}s</div><div class="ms">Setup + testing</div></div>
        </div>
      `;

      let tableSectionHtml = '';
      if (cases.length > 0) {
        const pills = [
          ['all', `All (${cases.length})`],
          ['passed', `Passed (${passed})`],
          ['failed', `Failed (${failed})`],
          ['skipped', `Skipped (${skippedCount})`],
        ];
        tableSectionHtml = `
          <div class="tc-filter-bar">
            <div class="tc-pills">
              ${pills.map(([key, label]) => `<button type="button" class="tc-pill ${state.tcStatusFilter === key ? 'active' : ''}" data-tc-filter="${key}">${label}</button>`).join('')}
            </div>
            <input id="tcSearchInput" type="search" placeholder="Search test case..." value="${escapeHtml(state.tcSearch)}" style="min-width:190px;" />
          </div>
          <div id="tcTableContainer">${renderTestCasesTable(cases, d.target_files)}</div>
        `;
      } else if (d.status !== 'skipped') {
        tableSectionHtml = `<pre class="raw">${escapeHtml(d.stdout || d.stderr || '(no test cases reported)')}</pre>`;
      }

      const failBlock = pt.failures_block
        ? `<div class="failure-box"><div class="failure-title" style="display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap;"><span>Failure / Collection Traceback</span><button type="button" id="suggestFixBtn" style="padding:4px 10px; font-size:11.5px;">🤖 Suggest Source Bug-Fix Patch</button></div><pre class="raw">${escapeHtml(pt.failures_block)}</pre><div id="suggestFixOut" style="margin-top:8px;"></div></div>`
        : '';

      const warnBlock = pt.warnings_count > 0 && pt.warnings_block
        ? `<details class="warn-box"><summary>${pt.warnings_count} pytest warning(s) from target repo (click to expand)</summary><pre class="raw" style="margin-top:8px;">${escapeHtml(pt.warnings_block)}</pre></details>`
        : '';

      return summaryHtml + tableSectionHtml + failBlock + warnBlock + stagesDrawer;
    }

    async function renderDetail() {
      const d = state.currentDetail;
      if (!d) return;

      document.getElementById('detailTitle').textContent =
        `${d.short_sha} — ${d.commit_message || d.run_id}`;
      const hasCode = Boolean(d.generated_test_code);
      document.getElementById('copyCodeBtn').style.display = hasCode ? 'inline-block' : 'none';
      document.getElementById('downloadCodeBtn').style.display = hasCode ? 'inline-block' : 'none';
      document.getElementById('downloadReportBtn').style.display = 'inline-block';
      document.getElementById('downloadSarifBtn').style.display = 'inline-block';
      document.getElementById('copyPrSummaryBtn').style.display = 'inline-block';

      const filesHtml = (d.target_files || []).length
        ? `<div class="file-chips">${d.target_files.map(f => `<span class="chip">📄 ${escapeHtml(f)}</span>`).join('')}</div>`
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
      } else if (state.activeTab === 'coverage') {
        const cov = d.coverage_report || {};
        const mods = cov.modules || [];
        if (!cov.measured || !mods.length) {
          bodyTabHtml = '<div class="empty">Coverage: Not measured for this run (execute a Python suite with coverage.py enabled to view line-by-line highlights).</div>';
        } else {
          bodyTabHtml = `
            <div style="margin-bottom:10px; font-size:12.5px; color:var(--muted);">
              Click any module below to inspect green (covered) vs red (uncovered) source lines:
            </div>
            <div class="file-chips" style="margin-bottom:12px;">
              ${mods.map(m => `<button type="button" class="chip cov-mod-btn" data-cov-file="${escapeHtml(m.file)}">📄 ${escapeHtml(m.file)} (${escapeHtml(m.percent)}%)</button>`).join('')}
            </div>
            <div id="covLinesBox" class="code-wrap"><div class="empty">Select a module above to inspect line coverage.</div></div>
          `;
        }
      } else {
        const combined = [d.stdout, d.stderr].filter(Boolean).join('\\n--- STDERR ---\\n');
        bodyTabHtml = `
          <h4 style="margin:0 0 8px; font-size:12px; color:var(--muted);">DOCKER SANDBOX STDOUT / STDERR</h4>
          <pre class="raw" style="margin-bottom:14px;">${escapeHtml(combined || '(empty)')}</pre>
          <h4 style="margin:0 0 8px; font-size:12px; color:var(--muted);">RAW RUN REPORT JSON</h4>
          <pre class="raw">${escapeHtml(JSON.stringify(d, null, 2))}</pre>
        `;
      }

      const exitCodeVal = d.sandbox_exit_code;
      const exitHtml = exitCodeVal === 0
        ? '<span class="badge passed">0 (OK)</span>'
        : exitCodeVal !== null && exitCodeVal !== undefined
          ? `<span class="badge failed">${escapeHtml(exitCodeVal)}</span>`
          : '-';
      const totalTestsTab = (d.parsed_tests && d.parsed_tests.total) || 0;
      const resultsTabLabel = totalTestsTab > 0 ? `✓ Unit Test Results (${totalTestsTab})` : 'Unit Test Results';

      document.getElementById('detailBody').innerHTML = `
        ${extraNote}
        ${filesHtml}
        <details class="meta-drawer">
          <summary><span>Technical Run Metadata &amp; Commit Details (${escapeHtml(d.short_sha)})</span><span style="font-size:11px; color:var(--muted);">Exit Code: ${exitHtml}</span></summary>
          <div class="detail-meta" style="margin-top:10px; margin-bottom:0;">
            <div>
              <span class="k">Commit SHA</span>
              <span class="v" style="display:flex; align-items:center; gap:6px;">
                <span>${escapeHtml(d.commit_sha)}</span>
                <button type="button" id="copyShaInlineBtn" title="Copy SHA" style="padding:1px 5px; font-size:10.5px;">⧉</button>
              </span>
            </div>
            <div><span class="k">Source</span><span class="v">${escapeHtml(d.source_label || 'local')}</span></div>
            <div><span class="k">Generated Suite</span><span class="v">${escapeHtml(d.generated_test_path || '-')}</span></div>
            <div><span class="k">Report JSON</span><span class="v">${escapeHtml(d.report_path || '-')}</span></div>
            <div><span class="k">Exit Code</span><span class="v">${exitHtml}</span></div>
          </div>
        </details>
        <div class="tabs">
          <button class="tab-btn ${state.activeTab === 'tests' ? 'active' : ''}" data-tab="tests">${resultsTabLabel}</button>
          <button class="tab-btn ${state.activeTab === 'coverage' ? 'active' : ''}" data-tab="coverage">Coverage Map</button>
          <button class="tab-btn ${state.activeTab === 'code' ? 'active' : ''}" data-tab="code">Generated Tests (.py)</button>
          <button class="tab-btn ${state.activeTab === 'diff' ? 'active' : ''}" data-tab="diff">Commit Diff</button>
          <button class="tab-btn ${state.activeTab === 'raw' ? 'active' : ''}" data-tab="raw">Raw Console &amp; JSON</button>
        </div>
        <div id="tabPanel">${bodyTabHtml}</div>
      `;

      const copyShaBtn = document.getElementById('copyShaInlineBtn');
      if (copyShaBtn) {
        copyShaBtn.onclick = async () => {
          try {
            await navigator.clipboard.writeText(d.commit_sha || '');
            copyShaBtn.textContent = '✓';
            setTimeout(() => { copyShaBtn.textContent = '⧉'; }, 1200);
          } catch (_) {}
        };
      }

      document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.onclick = () => {
          state.activeTab = btn.dataset.tab;
          renderDetail();
        };
      });

      document.querySelectorAll('[data-tc-filter]').forEach(pill => {
        pill.onclick = () => {
          state.tcStatusFilter = pill.dataset.tcFilter;
          document.querySelectorAll('[data-tc-filter]').forEach(p => p.classList.toggle('active', p === pill));
          const container = document.getElementById('tcTableContainer');
          if (container) container.innerHTML = renderTestCasesTable((d.parsed_tests && d.parsed_tests.cases) || [], d.target_files);
        };
      });
      const tcSearchEl = document.getElementById('tcSearchInput');
      if (tcSearchEl) {
        tcSearchEl.oninput = (ev) => {
          state.tcSearch = ev.target.value;
          const container = document.getElementById('tcTableContainer');
          if (container) container.innerHTML = renderTestCasesTable((d.parsed_tests && d.parsed_tests.cases) || [], d.target_files);
        };
      }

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

      document.querySelectorAll('.cov-mod-btn').forEach(btn => {
        btn.onclick = async () => {
          const fpath = btn.dataset.covFile;
          const box = document.getElementById('covLinesBox');
          if (!box || !fpath) return;
          box.innerHTML = '<div class="empty">Loading line coverage...</div>';
          try {
            const covRes = await fetchJson(`/api/runs/${encodeURIComponent(d.run_id)}/coverage?file=${encodeURIComponent(fpath)}`);
            const lines = covRes.lines || [];
            box.innerHTML = lines.length
              ? lines.map(l => `<div class="cov-line cov-${l.cov === 'covered' ? 'hit' : (l.cov === 'uncovered' ? 'miss' : 'neutral')}"><span class="ln">${l.line}</span><span class="src">${escapeHtml(l.text)}</span></div>`).join('')
              : '<div class="empty">Source lines unavailable in current workspace.</div>';
          } catch (err) {
            box.innerHTML = `<div class="empty">${escapeHtml(err.message)}</div>`;
          }
        };
      });

      const fixBtn = document.getElementById('suggestFixBtn');
      if (fixBtn) {
        fixBtn.onclick = async () => {
          const outEl = document.getElementById('suggestFixOut');
          fixBtn.disabled = true;
          fixBtn.textContent = 'Analyzing bug...';
          try {
            const res = await fetchJson(`/api/runs/${encodeURIComponent(d.run_id)}/suggest-fix`, { method: 'POST', body: '{}' });
            outEl.innerHTML = `<div style="padding:10px; border-radius:8px; background:var(--panel-2); border:1px solid var(--border);"><strong>AI Root Cause (${escapeHtml(res.confidence || 'medium')}):</strong> ${escapeHtml(res.root_cause || '')}<pre class="raw" style="margin-top:8px;">${escapeHtml(res.patch || '')}</pre></div>`;
            showActionPopup('Bug-Fix Patch Ready', 'Generated suggested diff patch', 'success');
          } catch (err) {
            outEl.innerHTML = `<div class="empty">${escapeHtml(err.message)}</div>`;
          } finally {
            fixBtn.disabled = false;
            fixBtn.textContent = '🤖 Suggest Source Bug-Fix Patch';
          }
        };
      }
    }

    let _stepperJobId = null;
    let _visualStepIdx = 0;
    let _stepperTimer = null;
    let _lastJobSnapshot = null;

    function updateStepper(job) {
      const order = ['diff', 'gen', 'sandbox', 'repair', 'done'];
      if (job.job_id && job.job_id !== _stepperJobId) {
        _stepperJobId = job.job_id;
        _visualStepIdx = 0;
        if (_stepperTimer) { clearTimeout(_stepperTimer); _stepperTimer = null; }
      }
      _lastJobSnapshot = job;

      const rawEffective = job.status === 'error' ? (job.failed_stage || job.stage || 'sandbox') : job.stage;
      const targetIdx = Math.max(0, order.indexOf(rawEffective));
      if (targetIdx > _visualStepIdx) {
        _visualStepIdx += 1;
        if (_visualStepIdx < targetIdx && !_stepperTimer) {
          _stepperTimer = setTimeout(() => {
            _stepperTimer = null;
            if (_lastJobSnapshot) updateStepper(_lastJobSnapshot);
          }, 260);
        }
      }
      const effectiveStage = order[_visualStepIdx] || rawEffective;
      const currentIdx = _visualStepIdx;
      const isSkippedCommit = Boolean(job.report && job.report.status === 'skipped' && effectiveStage === 'done');
      const isErrorJob = job.status === 'error' && effectiveStage === rawEffective;

      const pctMap = { queued: 8, diff: 20, gen: 45, sandbox: 68, repair: 85, done: 100, error: 68 };
      const pct = pctMap[effectiveStage] ?? 15;
      const stepNum = effectiveStage === 'done' ? 5 : Math.max(1, currentIdx + 1);
      const fillEl = document.getElementById('pipeProgressFill');
      fillEl.style.width = `${pct}%`;
      fillEl.classList.toggle('error', isErrorJob);

      const commitPrefix = (job.total_count || 1) > 1
        ? `Commit ${Math.min(job.total_count, (job.completed_count || 0) + (job.status === 'running' ? 1 : 0))}/${job.total_count} (${(job.current_sha || '').slice(0, 7)})  •  `
        : '';
      document.getElementById('pipeProgressLabel').textContent =
        isErrorJob
          ? `${commitPrefix}Failed at Step ${stepNum} / 5`
          : effectiveStage === 'done'
            ? `${commitPrefix}Completed 5 / 5 steps`
            : `${commitPrefix}Executing Step ${stepNum} / 5`;
      document.getElementById('pipeProgressPct').textContent = `${pct}%`;

      document.querySelectorAll('.stepper .step').forEach(el => {
        const key = el.dataset.step;
        const idx = order.indexOf(key);
        const labelSpan = el.querySelector('span:last-child');
        el.classList.remove('active', 'done', 'repair-active', 'error', 'skipped-ok');

        if (key === 'repair' && labelSpan) {
          if (job.repair_attempted && job.stage === 'repair') {
            labelSpan.textContent = '4. Self-Repair (1/1 · Repairing)';
          } else if (job.repair_attempted && job.stage === 'done') {
            labelSpan.textContent = job.report && job.report.status === 'passed'
              ? '4. Self-Repair (1/1 · 100% Match)'
              : '4. Self-Repair (1/1 · Applied)';
          } else if (job.stage === 'done' && isSkippedCommit) {
            labelSpan.textContent = '4. Self-Repair (N/A · Skipped)';
          } else if (job.stage === 'done' && job.report && job.report.status === 'passed') {
            labelSpan.textContent = '4. Self-Repair (100% Match)';
          } else if (job.stage === 'done') {
            labelSpan.textContent = '4. Self-Repair (0/1 · Verified)';
          } else {
            labelSpan.textContent = '4. Self-Repair (0/1)';
          }
        }
        if (key === 'done' && labelSpan) {
          if (job.stage === 'done' && job.report && job.report.status === 'failed') {
            labelSpan.textContent = '5. Report (Failed)';
          } else if (job.stage === 'done' && isSkippedCommit) {
            labelSpan.textContent = '5. Report (Skipped)';
          } else if (job.stage === 'done' && job.report && job.report.status === 'passed') {
            labelSpan.textContent = '5. Verified Report (100% Match)';
          } else {
            labelSpan.textContent = '5. Verified Report';
          }
        }

        if (isErrorJob) {
          if (idx < currentIdx) {
            if (key === 'repair' && !job.repair_attempted) {
              el.classList.add('skipped-ok');
            } else {
              el.classList.add('done');
            }
          } else if (idx === Math.max(0, currentIdx)) {
            el.classList.add('error');
          }
          return;
        }

        if (job.stage === 'done') {
          if (isSkippedCommit && (key === 'gen' || key === 'sandbox' || key === 'repair')) {
            el.classList.add('skipped-ok');
            return;
          }
          el.classList.add('done');
          return;
        }
        if (idx < currentIdx) {
          if (key === 'repair' && !job.repair_attempted) {
            el.classList.add('skipped-ok');
            return;
          }
          el.classList.add('done');
        } else if (idx === currentIdx) {
          el.classList.add(key === 'repair' ? 'repair-active' : 'active');
        }
      });
    }

    function renderBatchPills(job) {
      const box = document.getElementById('batchCommitPills');
      const shas = job.shas || [];
      if (shas.length <= 1) {
        box.style.display = 'none';
        box.innerHTML = '';
        return;
      }
      box.style.display = 'flex';
      const reports = job.reports || [];
      box.innerHTML = shas.map((s, idx) => {
        const shortS = s.slice(0, 7);
        const rep = reports[idx];
        let cls = '';
        let icon = '○';
        if (rep) {
          cls = rep.status || 'passed';
          icon = cls === 'passed' ? '✓' : cls === 'skipped' ? '—' : '✕';
        } else if (job.status === 'running' && idx === reports.length) {
          cls = 'running';
          icon = '⟳';
        }
        return `<span class="batch-pill ${escapeHtml(cls)}">${icon} ${escapeHtml(shortS)}</span>`;
      }).join('');
    }

    function renderLiveJob(job) {
      const box = document.getElementById('liveJobBox');
      box.classList.add('show');
      const progressSuffix = (job.total_count || 1) > 1
        ? ` (${job.completed_count || 0}/${job.total_count})`
        : '';
      document.getElementById('liveJobTitle').textContent =
        job.status === 'completed'
          ? `Completed commit ${job.sha}${progressSuffix}`
          : job.status === 'error'
            ? `Job failed for ${job.sha}: ${job.error}`
            : `Generating & running unit tests for ${job.sha}${progressSuffix}...`;
      document.getElementById('liveJobElapsed').textContent = `${job.elapsed_seconds}s`;
      renderBatchPills(job);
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
        for (const r of (job.reports || [])) {
          if (r && r.run_id) state.sessionRunIds.add(r.run_id);
        }
        renderLiveJob(job);
        if ((job.completed_count || 0) > state.lastJobCompletedCount && job.status === 'running') {
          state.lastJobCompletedCount = job.completed_count;
          await loadRuns(false);
          if (job.report && job.report.run_id) {
            state.activeTab = 'tests';
            await selectRun(job.report.run_id);
          }
        }
        if (job.status === 'completed' || job.status === 'error') {
          clearInterval(state.jobPollTimer);
          state.jobPollTimer = null;
          state.activeJobId = null;
          state.lastJobCompletedCount = 0;
          const btn = document.getElementById('runBtn');
          btn.disabled = false;
          btn.innerHTML = '⚡ Generate &amp; Run Tests <span class="kbd">⌘R</span>';
          updateSelectedCountUi();
          await loadRuns(false);
          if (job.report && job.report.run_id) {
            state.activeTab = 'tests';
            await selectRun(job.report.run_id);
          }
        }
      } catch (err) {
        clearInterval(state.jobPollTimer);
        state.jobPollTimer = null;
        state.activeJobId = null;
        state.lastJobCompletedCount = 0;
        const btn = document.getElementById('runBtn');
        btn.disabled = false;
        btn.innerHTML = '⚡ Generate &amp; Run Tests <span class="kbd">⌘R</span>';
        updateSelectedCountUi();
        showBanner(`Job polling error: ${err.message}`);
      }
    }

    async function startJobWithPayload(payload) {
      hideBanner();
      state.lastJobCompletedCount = 0;
      state.runScope = 'session';
      const scopeSel = document.getElementById('runScopeSelect');
      if (scopeSel) scopeSel.value = 'session';

      const targetDesc = payload.shas ? `${payload.shas.length} commit(s)` : payload.sha;
      showLaunchToast(`Launching 5-step pipeline for ${targetDesc}...`, 2200);
      resetDashboardToZero(
        `Running Pipeline (${targetDesc})`,
        `<div class="empty">Pipeline started for <strong>${escapeHtml(targetDesc)}</strong>. Previous dashboard counters refreshed to zero — results will appear dynamically as each step completes.</div>`
      );

      const btn = document.getElementById('runBtn');
      const selBtn = document.getElementById('runSelectedBtn');
      btn.disabled = true;
      btn.textContent = 'Running...';
      selBtn.disabled = true;
      try {
        const job = await fetchJson('/api/jobs', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });
        state.activeJobId = job.job_id;
        renderLiveJob(job);
        document.getElementById('liveJobBox').scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        if (state.jobPollTimer) clearInterval(state.jobPollTimer);
        state.jobPollTimer = setInterval(() => pollJob(job.job_id), 350);
      } catch (err) {
        btn.disabled = false;
        btn.innerHTML = '⚡ Generate &amp; Run Tests <span class="kbd">⌘R</span>';
        updateSelectedCountUi();
        showBanner(`Failed to start run: ${err.message}`);
      }
    }

    document.querySelectorAll('[data-source-tab]').forEach(tabBtn => {
      tabBtn.onclick = () => {
        const key = tabBtn.dataset.sourceTab;
        document.querySelectorAll('[data-source-tab]').forEach(b => b.classList.toggle('active', b === tabBtn));
        document.querySelectorAll('[data-source-pane]').forEach(p => {
          p.classList.toggle('active', p.dataset.sourcePane === key);
        });
        showActionPopup('Source Tab Selected', tabBtn.textContent.trim(), 'info');
      };
    });

    document.getElementById('connectGithubBtn').onclick = () => {
      const url = document.getElementById('githubUrlInput').value.trim();
      const branch = document.getElementById('githubBranchInput').value.trim();
      const token = document.getElementById('githubTokenInput').value.trim();
      if (!url) {
        showBanner('Enter a GitHub repository URL (e.g., https://github.com/owner/repo).');
        showActionPopup('Missing GitHub URL', 'Enter owner/repo or https://github.com/owner/repo', 'warn');
        return;
      }
      askConfirm({
        icon: '🔗',
        title: 'Connect & Scan GitHub Repository?',
        message: 'Delta Test AI will clone/sync this repository, scan all branches and commits, and reset the current session dashboard to zero.',
        chips: [url, branch ? `branch: ${branch}` : 'default branch', token ? 'PAT provided' : 'public access'],
        confirmLabel: 'Connect & Scan',
        onConfirm: async () => {
          hideBanner();
          const btn = document.getElementById('connectGithubBtn');
          btn.disabled = true;
          btn.textContent = 'Cloning & Scanning...';
          showCenterOverlay(
            'Connecting & Scanning GitHub Repo...',
            url,
            [
              '1. Connecting & authenticating with GitHub',
              '2. Cloning & syncing repository branches',
              '3. Scanning Python files & all commit history',
            ]
          );
          try {
            const data = await fetchJson('/api/sources/github', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ url, branch: branch || null, token: token || null }),
            });
            applySourceAndScan(data, { resetSession: true });
            const totalCommits = (data.scan && data.scan.total_commits) || 0;
            showBanner(`Connected ${data.source.label} — scanned ${totalCommits} commit(s). Select commits below to run tests.`);
            showActionPopup('GitHub Repo Connected', `${data.source.label} (${totalCommits} commits scanned)`, 'success');
          } catch (err) {
            showBanner(`GitHub connect failed: ${err.message}`);
            showActionPopup('GitHub Connect Failed', err.message, 'error');
          } finally {
            hideCenterOverlay();
            btn.disabled = false;
            btn.textContent = 'Connect & Scan Repo';
          }
        },
      });
    };

    const _SKIP_CLIENT_DIRS = new Set(['.venv', 'venv', 'node_modules', '__pycache__', '.pytest_cache', '.mypy_cache', '.ruff_cache', 'dist', 'build']);

    document.getElementById('folderInput').onchange = async (e) => {
      const rawFiles = Array.from(e.target.files || []);
      if (!rawFiles.length) return;
      hideBanner();
      const statusEl = document.getElementById('uploadStatus');
      statusEl.textContent = `Reading ${rawFiles.length} file(s) from folder...`;
      showCenterOverlay(
        'Uploading & Scanning Folder...',
        `Processing ${rawFiles.length} file(s) from your folder`,
        [
          '1. Reading local folder structure',
          '2. Uploading source files to workspace',
          '3. Scanning Python modules & commit snapshots',
        ]
      );
      try {
        const firstRel = rawFiles[0].webkitRelativePath || rawFiles[0].name;
        const folderName = firstRel.includes('/') ? firstRel.split('/')[0] : 'uploaded-folder';
        const filesPayload = [];
        let skipped = 0;
        for (const f of rawFiles) {
          const rel = f.webkitRelativePath || f.name;
          const parts = rel.split('/');
          if (parts.some(p => _SKIP_CLIENT_DIRS.has(p))) {
            skipped += 1;
            continue;
          }
          const buf = await f.arrayBuffer();
          filesPayload.push({ path: rel, content_b64: arrayBufferToBase64(buf) });
        }
        statusEl.textContent = `Uploading ${filesPayload.length} file(s) (${skipped} ignored)...`;
        const data = await fetchJson('/api/sources/upload', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ folder_name: folderName, files: filesPayload }),
        });
        applySourceAndScan(data, { resetSession: true });
        statusEl.textContent = `Uploaded "${data.source.label}" (${filesPayload.length} files scanned).`;
        showBanner(`Uploaded folder "${data.source.label}". Ready to generate & run unit tests.`);
      } catch (err) {
        statusEl.textContent = `Upload failed: ${err.message}`;
        showBanner(`Folder upload failed: ${err.message}`);
      } finally {
        hideCenterOverlay();
        e.target.value = '';
      }
    };

    document.getElementById('zipInput').onchange = async (e) => {
      const file = (e.target.files || [])[0];
      if (!file) return;
      hideBanner();
      const statusEl = document.getElementById('uploadStatus');
      statusEl.textContent = `Uploading ${file.name}...`;
      showCenterOverlay(
        'Extracting & Scanning ZIP Archive...',
        file.name,
        [
          '1. Uploading archive to workspace',
          '2. Extracting source files & git history',
          '3. Scanning Python modules & commits',
        ]
      );
      try {
        const buf = await file.arrayBuffer();
        let apiTok = '';
        try { apiTok = localStorage.getItem('deltatest_api_token') || ''; } catch (_) {}
        const zipHeaders = {
          'Content-Type': 'application/zip',
          'X-Filename': encodeURIComponent(file.name),
        };
        if (apiTok) zipHeaders['X-API-Key'] = apiTok;
        const resp = await fetch('/api/sources/upload-zip', {
          method: 'POST',
          headers: zipHeaders,
          body: buf,
        });
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
        applySourceAndScan(data, { resetSession: true });
        statusEl.textContent = `Uploaded ZIP "${data.source.label}".`;
        showBanner(`Uploaded "${data.source.label}" and scanned commits.`);
      } catch (err) {
        statusEl.textContent = `ZIP upload failed: ${err.message}`;
        showBanner(`ZIP upload failed: ${err.message}`);
      } finally {
        hideCenterOverlay();
        e.target.value = '';
      }
    };

    document.getElementById('useLocalBtn').onclick = () => {
      askConfirm({
        icon: '📁',
        title: 'Switch to Local Repository?',
        message: 'This will switch the active codebase back to the configured local repository and reset current session metrics to zero.',
        chips: [document.getElementById('localRepoPathText').textContent || 'Local Repo'],
        confirmLabel: 'Use Local Repo',
        onConfirm: async () => {
          hideBanner();
          showCenterOverlay(
            'Scanning Local Repository...',
            'Indexing branches, Python files & commit history',
            [
              '1. Opening local Git repository',
              '2. Indexing Python source & test files',
              '3. Scanning recent commits',
            ]
          );
          try {
            const data = await fetchJson('/api/sources/local', { method: 'POST' });
            applySourceAndScan(data, { resetSession: true });
            showBanner(`Switched to local repository: ${data.source.label}`);
            showActionPopup('Switched to Local Repo', data.source.label, 'success');
          } catch (err) {
            showBanner(`Failed to switch to local repo: ${err.message}`);
            showActionPopup('Local Switch Failed', err.message, 'error');
          } finally {
            hideCenterOverlay();
          }
        },
      });
    };

    document.getElementById('branchSelect').onchange = (e) => {
      const branch = e.target.value;
      if (!branch) return;
      askConfirm({
        icon: '🌿',
        title: `Switch Branch to "${branch}"?`,
        message: 'Switching branches will rescan the repository commit history and reset session metrics.',
        chips: [`branch: ${branch}`],
        confirmLabel: 'Switch Branch',
        onCancel: () => {
          if (state.lastBranch) e.target.value = state.lastBranch;
        },
        onConfirm: async () => {
          hideBanner();
          showCenterOverlay(
            `Switching to Branch "${branch}"...`,
            'Rescanning commits on selected branch'
          );
          try {
            const data = await fetchJson('/api/sources/branch', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ branch }),
            });
            applySourceAndScan(data, { resetSession: true });
            showActionPopup('Branch Switched', `Active branch: ${branch}`, 'success');
          } catch (err) {
            if (state.lastBranch) e.target.value = state.lastBranch;
            showBanner(`Branch switch failed: ${err.message}`);
            showActionPopup('Branch Switch Failed', err.message, 'error');
          } finally {
            hideCenterOverlay();
          }
        },
      });
    };

    document.getElementById('rescanBtn').onclick = () => {
      askConfirm({
        icon: '🔄',
        title: 'Rescan & Sync Repository?',
        message: 'This will fetch the latest commits and re-index Python files in the active codebase.',
        chips: [(state.activeSource && state.activeSource.label) || 'Active Source'],
        confirmLabel: 'Rescan Now',
        onConfirm: async () => {
          hideBanner();
          const btn = document.getElementById('rescanBtn');
          btn.disabled = true;
          btn.textContent = 'Syncing...';
          showCenterOverlay(
            'Syncing & Rescanning Repository...',
            'Fetching latest commits and file changes'
          );
          try {
            const data = await fetchJson('/api/scan', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ refresh: true }),
            });
            applySourceAndScan(data, { resetSession: false });
            showActionPopup('Repository Rescanned', `${(data.scan && data.scan.total_commits) || 0} commit(s) indexed`, 'success');
          } catch (err) {
            showBanner(`Rescan failed: ${err.message}`);
            showActionPopup('Rescan Failed', err.message, 'error');
          } finally {
            hideCenterOverlay();
            btn.disabled = false;
            btn.textContent = 'Rescan / Sync';
          }
        },
      });
    };

    document.getElementById('toggleExplorerBtn').onclick = () => {
      state.explorerVisible = !state.explorerVisible;
      document.getElementById('commitExplorer').style.display = state.explorerVisible ? 'block' : 'none';
      document.getElementById('toggleExplorerBtn').textContent = state.explorerVisible ? 'Hide Commits' : 'Show Commits';
      showActionPopup(state.explorerVisible ? 'Commit Explorer Shown' : 'Commit Explorer Hidden', '', 'info');
    };

    document.getElementById('commitSearchInput').oninput = renderScannedCommits;
    document.getElementById('testableOnlyChk').onchange = () => {
      renderScannedCommits();
      showActionPopup(
        document.getElementById('testableOnlyChk').checked ? 'Showing Testable Python Commits' : 'Showing All Commits',
        '',
        'info'
      );
    };

    document.getElementById('selectLatestTestableBtn').onclick = () => {
      const commits = (state.scanData && state.scanData.commits) || [];
      const latest = commits.find(c => c.is_testable);
      state.selectedCommits.clear();
      if (latest) state.selectedCommits.add(latest.sha);
      renderScannedCommits();
      showActionPopup(
        latest ? 'Selected Latest Testable Commit' : 'No Testable Python Commits Found',
        latest ? `${latest.short_sha} — ${latest.message}` : '',
        latest ? 'success' : 'warn'
      );
    };

    document.getElementById('selectLatest3Btn').onclick = () => {
      const commits = (state.scanData && state.scanData.commits) || [];
      const testable = commits.filter(c => c.is_testable).slice(0, 3);
      state.selectedCommits.clear();
      for (const c of testable) state.selectedCommits.add(c.sha);
      renderScannedCommits();
      showActionPopup(`Selected ${testable.length} Testable Commit(s)`, testable.map(c => c.short_sha).join(', '), testable.length ? 'success' : 'warn');
    };

    document.getElementById('clearSelectedBtn').onclick = () => {
      state.selectedCommits.clear();
      renderScannedCommits();
      showActionPopup('Selection Cleared', '0 commits selected', 'info');
    };

    document.getElementById('runSelectedBtn').onclick = () => {
      const shas = Array.from(state.selectedCommits);
      if (!shas.length) return;
      askConfirm({
        icon: '⚡',
        title: `Run Tests for ${shas.length} Selected Commit(s)?`,
        message: 'Previous session metrics will reset to zero and the 5-step pipeline will run for each selected commit.',
        chips: shas.map(s => s.slice(0, 7)),
        confirmLabel: `Run ${shas.length} Commit(s)`,
        onConfirm: () => startJobWithPayload({ shas, allow_repair: true }),
      });
    };

    document.getElementById('recentCommits').onchange = (e) => {
      if (e.target.value) {
        document.getElementById('shaInput').value = e.target.value;
        showActionPopup('Commit Selected', e.target.value, 'info');
      }
    };
    document.getElementById('statusFilter').onchange = () => {
      renderRunList();
      showActionPopup('Run Filter Updated', `Status: ${document.getElementById('statusFilter').value}`, 'info');
    };
    document.getElementById('searchInput').oninput = renderRunList;
    document.getElementById('runScopeSelect').onchange = (e) => {
      state.runScope = e.target.value;
      refreshRunsAndKpis(true);
      showActionPopup('History Scope Updated', e.target.options[e.target.selectedIndex].text, 'info');
    };
    document.getElementById('refreshBtn').onclick = async () => {
      await loadRuns(true);
      showActionPopup('Dashboard Refreshed', 'Loaded latest run reports', 'success');
    };

    function openReportModal() {
      const d = state.currentDetail;
      if (!d) return;
      document.getElementById('reportModalDesc').textContent =
        `Choose a formatted unit test report format for commit ${d.short_sha}:`;
      document.getElementById('reportModal').classList.add('show');
    }

    function closeReportModal() {
      document.getElementById('reportModal').classList.remove('show');
    }

    function triggerReportDownload(format) {
      const d = state.currentDetail;
      if (!d) return;
      const includeCode = document.getElementById('includeCodeReportChk').checked ? '1' : '0';
      const tsSlug = (d.run_id && d.run_id.split('_')[1]) || new Date().toISOString().replace(/[-:]/g, '').slice(0, 15) + 'Z';
      const fname = `deltatest_report_${d.short_sha}_${tsSlug}.${format}`;
      const url = `/api/runs/${encodeURIComponent(d.run_id)}/report?format=${encodeURIComponent(format)}&include_code=${includeCode}`;
      const a = document.createElement('a');
      a.href = url;
      a.download = fname;
      document.body.appendChild(a);
      a.click();
      a.remove();
      closeReportModal();
      showActionPopup(`Downloading ${format.toUpperCase()} Report`, fname, 'success');
    }

    async function openSecurityModal() {
      const modal = document.getElementById('securityModal');
      modal.classList.add('show');
      const rowsEl = document.getElementById('securityRows');
      try {
        const sec = await fetchJson('/api/security');
        const cf = sec.cloudflare || {};
        const rl = sec.rate_limit || {};
        const tel = sec.telemetry || {};
        const guards = sec.waf_guards || [];
        const items = [
          ['Integrated WAF & SSRF Guards', guards.length ? `${guards.length} Active (${guards.slice(0, 3).join(', ')})` : 'Active', 'passed'],
          ['Live Security Telemetry', `${tel.requests_inspected || 0} inspected · ${tel.total_blocks || 0} blocked`, 'passed'],
          ['Content Security Policy', sec.csp_nonce_active ? 'Strict Nonce (No unsafe-eval)' : 'Off', 'passed'],
          ['CSRF Origin Guard', sec.csrf_origin_guard ? 'Active (Same-Origin POST)' : 'Off', 'passed'],
          ['Rate Limiter (Edge/App)', `${rl.general_per_min}/min general · ${rl.heavy_per_min}/min heavy`, 'passed'],
          ['Sandbox Isolation', (sec.sandbox_isolation || []).join(', '), 'passed'],
          ['Client IP Detected', `${sec.client_ip}${sec.https_proxied ? ' (HTTPS Proxied)' : ''}`, 'passed'],
          ['Cloudflare Proxy Headers', cf.cf_ray ? `CF-RAY ${cf.cf_ray}` : (cf.proxy_headers_trusted ? 'Ready (CF-Connecting-IP)' : 'Disabled'), 'passed'],
          ['Cloudflare Zero Trust Access', cf.cf_access_required ? (cf.cf_access_user || 'Required') : 'Optional (CF_ACCESS_REQUIRED=false)', cf.cf_access_required ? 'passed' : 'skipped'],
          ['Cloudflare Turnstile Bot Shield', cf.turnstile_enabled ? 'Active (Siteverify)' : 'Optional (TURNSTILE_SITE_KEY unset)', cf.turnstile_enabled ? 'passed' : 'skipped'],
          ['Dashboard Access Token', sec.auth_token_required ? 'Required (X-API-Key / Bearer)' : 'Optional (Local Mode)', sec.auth_token_required ? 'passed' : 'skipped'],
        ];
        rowsEl.innerHTML = items.map(([k, v, st]) =>
          `<div class="sec-row"><strong>${escapeHtml(k)}</strong><span class="badge ${st}">${escapeHtml(v)}</span></div>`
        ).join('');
        if (sec.auth_token_required) {
          document.getElementById('apiTokenGateBox').style.display = 'block';
        }
      } catch (err) {
        rowsEl.innerHTML = `<div class="empty">${escapeHtml(err.message)}</div>`;
      }
    }

    function closeSecurityModal() {
      document.getElementById('securityModal').classList.remove('show');
    }

    document.getElementById('confirmCancelBtn').onclick = () => { if (_confirmResolver) _confirmResolver(false); };
    document.getElementById('confirmOkBtn').onclick = () => { if (_confirmResolver) _confirmResolver(true); };
    document.getElementById('confirmModal').onclick = (e) => {
      if (e.target.id === 'confirmModal' && _confirmResolver) _confirmResolver(false);
    };

    document.getElementById('securityBtn').onclick = openSecurityModal;
    document.getElementById('compareRunsBtn').onclick = () => {
      const runs = getVisibleRuns();
      const bSel = document.getElementById('cmpBaseSelect');
      const tSel = document.getElementById('cmpTargetSelect');
      const opts = runs.map(r => `<option value="${escapeHtml(r.run_id)}">${escapeHtml(r.short_sha)} — ${escapeHtml(r.status)} (${escapeHtml(r.run_id)})</option>`).join('');
      bSel.innerHTML = opts;
      tSel.innerHTML = opts;
      if (runs.length > 1) {
        tSel.selectedIndex = 0;
        bSel.selectedIndex = 1;
      }
      document.getElementById('cmpResultBox').innerHTML = '<div class="empty">Click "Compare Runs" to view diff & regressions.</div>';
      document.getElementById('compareModal').classList.add('show');
    };
    document.getElementById('closeCompareModalBtn').onclick = () => document.getElementById('compareModal').classList.remove('show');
    document.getElementById('runCompareBtn').onclick = async () => {
      const bId = document.getElementById('cmpBaseSelect').value;
      const tId = document.getElementById('cmpTargetSelect').value;
      const box = document.getElementById('cmpResultBox');
      if (!bId || !tId) return;
      box.innerHTML = '<div class="empty">Comparing runs...</div>';
      try {
        const cmp = await fetchJson(`/api/compare?base=${encodeURIComponent(bId)}&target=${encodeURIComponent(tId)}`);
        box.innerHTML = `
          <div class="sec-grid">
            <div class="sec-row"><strong>Pass Rate Change</strong><span class="badge ${cmp.pass_rate_delta >= 0 ? 'passed' : 'failed'}">${cmp.pass_rate_delta >= 0 ? '+' : ''}${cmp.pass_rate_delta}%</span></div>
            <div class="sec-row"><strong>Duration Change</strong><span class="badge skipped">${cmp.duration_delta_seconds >= 0 ? '+' : ''}${cmp.duration_delta_seconds}s</span></div>
            <div class="sec-row"><strong>Coverage Delta</strong><span class="badge passed">${cmp.coverage_delta_pct !== null ? `${cmp.coverage_delta_pct}%` : 'Not measured'}</span></div>
            <div class="sec-row"><strong>Newly Failing Tests</strong><span class="badge ${(cmp.newly_failing || []).length ? 'failed' : 'passed'}">${(cmp.newly_failing || []).length ? cmp.newly_failing.join(', ') : 'None'}</span></div>
            <div class="sec-row"><strong>Newly Fixed Tests</strong><span class="badge passed">${(cmp.newly_passing || []).length ? cmp.newly_passing.join(', ') : 'None'}</span></div>
          </div>
        `;
      } catch (err) {
        box.innerHTML = `<div class="empty">${escapeHtml(err.message)}</div>`;
      }
    };
    document.getElementById('closeSecurityModalBtn').onclick = closeSecurityModal;
    document.getElementById('securityModal').onclick = (e) => {
      if (e.target.id === 'securityModal') closeSecurityModal();
    };
    document.getElementById('saveTokenBtn').onclick = () => {
      const val = document.getElementById('accessTokenInput').value.trim();
      try { localStorage.setItem('deltatest_api_token', val); } catch (_) {}
      closeSecurityModal();
      showActionPopup('Access Token Saved', 'Reloading protected endpoints...', 'success');
      loadHealthAndCommits();
      loadRuns(false);
    };

    document.getElementById('themeToggleBtn').onclick = () => {
      const cur = document.documentElement.getAttribute('data-theme') || 'dark';
      const next = cur === 'light' ? 'dark' : 'light';
      applyTheme(next);
      showActionPopup('Theme Switched', `${next === 'light' ? 'Light' : 'Dark'} mode active`, 'success');
    };

    document.getElementById('downloadReportBtn').onclick = openReportModal;
    document.getElementById('downloadSarifBtn').onclick = () => triggerReportDownload('sarif');
    document.getElementById('copyPrSummaryBtn').onclick = async () => {
      const d = state.currentDetail;
      if (!d) return;
      const pt = d.parsed_tests || {};
      const counts = pt.counts || {};
      const md = [
        `### Delta Test AI Report — \\`${d.short_sha}\\``,
        `- **Status:** \\`${d.execution_status || String(d.status || '').toUpperCase()}\\``,
        `- **Tests:** ${counts.passed || 0} passed · ${counts.failed || 0} failed · ${counts.skipped || 0} skipped`,
        `- **Security:** \\`${d.security_status || 'clean'}\\` · **Duration:** \\`${d.duration_seconds}s\\``,
      ].join('\\n');
      try {
        await navigator.clipboard.writeText(md);
        showActionPopup('PR Summary Copied', `Copied Markdown summary for ${d.short_sha}`, 'success');
      } catch (_) {}
    };
    document.getElementById('closeReportModalBtn').onclick = closeReportModal;
    document.getElementById('downloadDocxBtn').onclick = () => triggerReportDownload('docx');
    document.getElementById('downloadPdfBtn').onclick = () => triggerReportDownload('pdf');
    document.getElementById('reportModal').onclick = (e) => {
      if (e.target.id === 'reportModal') closeReportModal();
    };
    document.getElementById('quickSearchBtn').onclick = () => {
      const el = document.getElementById('searchInput');
      el.focus();
      el.scrollIntoView({ behavior: 'smooth', block: 'center' });
      showActionPopup('Quick Search Ready', 'Type SHA or commit message to filter', 'info');
    };

    document.getElementById('toggleSourcePanelBtn').onclick = () => {
      const sec = document.getElementById('sourceSection');
      const hidden = sec.style.display === 'none';
      sec.style.display = hidden ? 'block' : 'none';
      showActionPopup(hidden ? 'Codebase Source Opened' : 'Codebase Source Collapsed', '', 'info');
    };

    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') {
        closeReportModal();
        closeSecurityModal();
        if (_confirmResolver) _confirmResolver(false);
      }
      if (e.key === 'Enter' && document.getElementById('confirmModal').classList.contains('show')) {
        e.preventDefault();
        if (_confirmResolver) _confirmResolver(true);
      }
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        document.getElementById('searchInput').focus();
      }
    });

    document.getElementById('copyCodeBtn').onclick = async () => {
      if (!state.currentDetail || !state.currentDetail.generated_test_code) return;
      try {
        await navigator.clipboard.writeText(state.currentDetail.generated_test_code);
        const btn = document.getElementById('copyCodeBtn');
        btn.textContent = 'Copied!';
        showActionPopup('Code Copied', `Copied test suite for ${state.currentDetail.short_sha}`, 'success');
        setTimeout(() => { btn.innerHTML = 'Copy Code <span class="kbd">⌘C</span>'; }, 1400);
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
      showActionPopup('Pytest File Downloaded', `test_delta_${d.short_sha}.py`, 'success');
    };

    document.getElementById('runBtn').onclick = () => {
      const sha = document.getElementById('shaInput').value.trim();
      if (!sha) {
        showBanner('Enter or select a commit SHA (e.g., HEAD) first.');
        showActionPopup('Commit SHA Required', 'Select a commit or enter HEAD first', 'warn');
        return;
      }
      const srcLabel = (state.activeSource && state.activeSource.label) || 'Active Repo';
      askConfirm({
        icon: '⚡',
        title: `Run 5-Step Pipeline for ${sha}?`,
        message: 'Previous dashboard counters will reset to zero and Delta Test AI will generate and sandbox-verify unit tests.',
        chips: [`commit: ${sha}`, srcLabel],
        confirmLabel: 'Generate & Run',
        onConfirm: () => startJobWithPayload({ sha, allow_repair: true }),
      });
    };

    initTheme();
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

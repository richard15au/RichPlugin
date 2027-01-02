#!/usr/bin/env python3
"""RichPlugin Model Leaderboard & Worker Dashboard (zero dependencies, Python 3 stdlib).

Reads ~/.config/rich-plugin/stats.jsonl written by worker.py.

Usage:
  dashboard.py --stats                           # Print model leaderboard in terminal
  dashboard.py --serve [--host 127.0.0.1] [--port 8787]  # Serve web dashboard (use --host 0.0.0.0 to self-host)
"""

import argparse
import json
import os
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

STATS_PATH = Path.home() / ".config/rich-plugin/stats.jsonl"
ACTIVE_PATH = Path.home() / ".config/rich-plugin/active-workers.json"


def load_active_workers() -> list[dict]:
    if not ACTIVE_PATH.is_file():
        return []
    try:
        data = json.loads(ACTIVE_PATH.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return []
    except Exception:
        return []
    alive = []
    for pid_str, info in data.items():
        try:
            os.kill(int(pid_str), 0)
            alive.append(info)
        except OSError:
            continue
    return alive


def load_entries() -> list[dict]:
    if not STATS_PATH.is_file():
        return []
    out = []
    for line in STATS_PATH.read_text(encoding="utf-8", errors="ignore").splitlines():
        s = line.strip()
        if not s:
            continue
        try:
            obj = json.loads(s)
            if isinstance(obj, dict):
                out.append(obj)
        except ValueError:
            continue
    return out


def aggregate(entries: list[dict]) -> dict:
    by_model = defaultdict(lambda: {"runs": 0, "ok": 0, "turns": 0, "tokens_in": 0, "tokens_out": 0, "dur": 0.0})
    by_role = defaultdict(lambda: {"runs": 0, "ok": 0})
    by_project = defaultdict(lambda: {"runs": 0, "ok": 0, "tokens": 0})

    for e in entries:
        ok = 1 if e.get("status") == "OK" else 0
        m = e.get("model") or "unknown"
        r = e.get("role") or "unknown"
        p = e.get("project") or "unknown"
        ti = int(e.get("tokens_in") or 0)
        to = int(e.get("tokens_out") or 0)
        tu = int(e.get("turns") or 0)
        du = float(e.get("duration_sec") or 0.0)

        bm = by_model[m]
        bm["runs"] += 1
        bm["ok"] += ok
        bm["turns"] += tu
        bm["tokens_in"] += ti
        bm["tokens_out"] += to
        bm["dur"] += du

        by_role[r]["runs"] += 1
        by_role[r]["ok"] += ok

        by_project[p]["runs"] += 1
        by_project[p]["ok"] += ok
        by_project[p]["tokens"] += ti + to

    models = []
    for name, d in by_model.items():
        n = d["runs"]
        models.append(
            {
                "model": name,
                "runs": n,
                "ok": d["ok"],
                "pass_rate": round((d["ok"] / n) * 100, 1) if n else 0.0,
                "avg_turns": round(d["turns"] / n, 1) if n else 0.0,
                "avg_sec": round(d["dur"] / n, 1) if n else 0.0,
                "tokens_in": d["tokens_in"],
                "tokens_out": d["tokens_out"],
            }
        )
    models.sort(key=lambda x: (-x["pass_rate"], -x["runs"], x["avg_sec"]))

    roles = [
        {"role": k, "runs": v["runs"], "pass_rate": round((v["ok"] / v["runs"]) * 100, 1)}
        for k, v in sorted(by_role.items())
    ]
    projects = [
        {"project": k, "runs": v["runs"], "pass_rate": round((v["ok"] / v["runs"]) * 100, 1), "tokens": v["tokens"]}
        for k, v in sorted(by_project.items(), key=lambda kv: -kv[1]["runs"])
    ]

    total_runs = len(entries)
    total_ok = sum(1 for e in entries if e.get("status") == "OK")
    return {
        "total_runs": total_runs,
        "overall_pass_rate": round((total_ok / total_runs) * 100, 1) if total_runs else 0.0,
        "total_tokens": sum(int(e.get("tokens_in") or 0) + int(e.get("tokens_out") or 0) for e in entries),
        "active_workers": load_active_workers(),
        "models": models,
        "roles": roles,
        "projects": projects,
        "recent": list(reversed(entries[-30:])),
    }


def print_terminal_stats() -> None:
    agg = aggregate(load_entries())
    if agg["total_runs"] == 0:
        print(f"No worker runs recorded yet in {STATS_PATH}.")
        print("Run `richplugin --check` in any project to log your first run.")
        return
    print(f"RichPlugin Worker Scoreboard ({agg['total_runs']} runs | {agg['overall_pass_rate']}% pass | {agg['total_tokens']:,} tokens)\n")
    print(f"{'MODEL':40s} {'RUNS':>5s} {'PASS%':>7s} {'TURNS':>6s} {'AVG_S':>6s} {'TOKENS(in/out)':>18s}")
    print("-" * 88)
    for m in agg["models"]:
        tok = f"{m['tokens_in']:,}/{m['tokens_out']:,}"
        print(f"{m['model'][:40]:40s} {m['runs']:5d} {m['pass_rate']:6.1f}% {m['avg_turns']:6.1f} {m['avg_sec']:6.1f} {tok:>18s}")
    print("\nRecent runs:")
    for r in agg["recent"][:8]:
        print(f"  [{r.get('status')}] {r.get('timestamp')} | {r.get('project')} ({r.get('role')}) | {r.get('model')} | {r.get('summary', '')[:70]}")


HTML_PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>RichPlugin — Worker & Model Dashboard</title>
<style>
  :root { --bg:#f8fafc; --card:#ffffff; --border:#e2e8f0; --text:#0f172a; --muted:#64748b; --ok:#059669; --fail:#dc2626; --accent:#2563eb; }
  * { box-sizing: border-box; }
  body { margin:0; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; background:var(--bg); color:var(--text); }
  .wrap { max-width:1100px; margin:0 auto; padding:28px 20px 48px; }
  header { display:flex; justify-content:space-between; align-items:center; margin-bottom:24px; flex-wrap:wrap; gap:12px; }
  h1 { margin:0; font-size:22px; letter-spacing:-0.02em; }
  .sub { color:var(--muted); font-size:13px; margin-top:4px; }
  button { background:var(--accent); color:#fff; border:none; border-radius:8px; padding:8px 14px; font-size:13px; font-weight:600; cursor:pointer; }
  button:hover { opacity:.92; }
  .grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(200px,1fr)); gap:14px; margin-bottom:22px; }
  .card { background:var(--card); border:1px solid var(--border); border-radius:12px; padding:16px 18px; box-shadow:0 1px 2px rgba(15,23,42,.04); }
  .kpi-label { font-size:12px; color:var(--muted); text-transform:uppercase; letter-spacing:.04em; }
  .kpi-val { font-size:26px; font-weight:700; margin-top:6px; }
  h2 { font-size:15px; margin:0 0 12px; }
  table { width:100%; border-collapse:collapse; font-size:13px; }
  th, td { text-align:left; padding:9px 10px; border-bottom:1px solid var(--border); }
  th { color:var(--muted); font-weight:600; font-size:12px; }
  .pill { display:inline-block; padding:2px 8px; border-radius:999px; font-size:11px; font-weight:700; }
  .ok { background:#d1fae5; color:var(--ok); }
  .fail { background:#fee2e2; color:var(--fail); }
  .live { background:#dbeafe; color:var(--accent); }
  .dot { display:inline-block; width:8px; height:8px; border-radius:50%; background:var(--ok); margin-right:6px; animation:pulse 1.5s infinite; }
  @keyframes pulse { 0%,100%{opacity:1} 50%{opacity:.3} }
  .bar-bg { width:90px; height:7px; background:#e2e8f0; border-radius:99px; display:inline-block; vertical-align:middle; margin-right:6px; overflow:hidden; }
  .bar { height:100%; background:var(--ok); }
  .split { display:grid; grid-template-columns:1fr 1fr; gap:14px; margin:22px 0; }
  @media (max-width:760px) { .split { grid-template-columns:1fr; } }
  code { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size:12px; }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>RichPlugin — Model & Worker Dashboard</h1>
      <div class="sub">Live model comparison across all opted-in projects (<code>~/.config/rich-plugin/stats.jsonl</code>)</div>
    </div>
    <button onclick="load()">Refresh</button>
  </header>
  <div class="grid" id="kpis"></div>
  <div class="card" style="margin-bottom:22px">
    <h2>Live Workers Activity <span style="font-weight:400;color:#64748b;font-size:12px">(auto-refreshes every 3s)</span></h2>
    <table id="live"></table>
  </div>
  <div class="card" style="margin-bottom:22px">
    <h2>Model Leaderboard</h2>
    <table id="models"></table>
  </div>
  <div class="split">
    <div class="card"><h2>By Role</h2><table id="roles"></table></div>
    <div class="card"><h2>By Project</h2><table id="projects"></table></div>
  </div>
  <div class="card">
    <h2>Recent Worker Runs</h2>
    <table id="recent"></table>
  </div>
</div>
<script>
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmtTools = t => {
  if (!t || typeof t !== 'object') return '—';
  const parts = Object.entries(t).map(([k,v]) => `${esc(k)}×${v}`);
  return parts.length ? `<code>${parts.join(' · ')}</code>` : '—';
};
async function load() {
  const d = await (await fetch('/api/stats')).json();
  document.getElementById('kpis').innerHTML = `
    <div class="card"><div class="kpi-label">Active Now</div><div class="kpi-val">${d.active_workers.length}</div></div>
    <div class="card"><div class="kpi-label">Total Worker Runs</div><div class="kpi-val">${d.total_runs}</div></div>
    <div class="card"><div class="kpi-label">Overall Pass Rate</div><div class="kpi-val">${d.overall_pass_rate}%</div></div>
    <div class="card"><div class="kpi-label">Total Tokens</div><div class="kpi-val">${d.total_tokens.toLocaleString()}</div></div>
  `;
  document.getElementById('live').innerHTML = '<tr><th>Status</th><th>Project</th><th>Role</th><th>Model</th><th>Turn</th><th>Current Action</th><th>Task</th></tr>' +
    (d.active_workers.length ? d.active_workers.map(w => `<tr>
      <td><span class="pill live"><span class="dot"></span>RUNNING</span></td>
      <td><code>${esc(w.project)}</code></td><td><code>${esc(w.role)}</code></td><td><code>${esc(w.model)}</code></td>
      <td>${w.turn}/${w.max_turns}</td><td><code>${esc(w.last_action)}</code></td><td>${esc(w.task)}</td>
    </tr>`).join('') : '<tr><td colspan="7" style="color:#64748b">Idle — no workers running right now.</td></tr>');
  document.getElementById('models').innerHTML = '<tr><th>Model</th><th>Runs</th><th>Pass Rate</th><th>Avg Turns</th><th>Avg Time</th><th>Tokens (in / out)</th></tr>' +
    (d.models.length ? d.models.map(m => `<tr>
      <td><code>${esc(m.model)}</code></td><td>${m.runs}</td>
      <td><span class="bar-bg"><span class="bar" style="width:${m.pass_rate}%"></span></span>${m.pass_rate}%</td>
      <td>${m.avg_turns}</td><td>${m.avg_sec}s</td>
      <td>${m.tokens_in.toLocaleString()} / ${m.tokens_out.toLocaleString()}</td>
    </tr>`).join('') : '<tr><td colspan="6" style="color:#64748b">No runs recorded yet.</td></tr>');
  document.getElementById('roles').innerHTML = '<tr><th>Role</th><th>Runs</th><th>Pass Rate</th></tr>' +
    d.roles.map(r => `<tr><td><code>${esc(r.role)}</code></td><td>${r.runs}</td><td>${r.pass_rate}%</td></tr>`).join('');
  document.getElementById('projects').innerHTML = '<tr><th>Project</th><th>Runs</th><th>Pass Rate</th><th>Tokens</th></tr>' +
    d.projects.map(p => `<tr><td><code>${esc(p.project)}</code></td><td>${p.runs}</td><td>${p.pass_rate}%</td><td>${p.tokens.toLocaleString()}</td></tr>`).join('');
  document.getElementById('recent').innerHTML = '<tr><th>Status</th><th>Time</th><th>Project</th><th>Role</th><th>Model</th><th>Tools Used</th><th>Summary</th></tr>' +
    d.recent.map(r => `<tr>
      <td><span class="pill ${r.status==='OK'?'ok':'fail'}">${esc(r.status)}</span></td>
      <td>${esc(r.timestamp)}</td><td><code>${esc(r.project)}</code></td><td><code>${esc(r.role)}</code></td>
      <td><code>${esc(r.model)}</code></td><td>${fmtTools(r.tools_used)}</td><td>${esc(r.summary)}</td>
    </tr>`).join('');
}
load();
setInterval(load, 3000);
</script>
</body>
</html>
"""


def serve_dashboard(host: str, port: int) -> None:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path.startswith("/api/stats"):
                body = json.dumps(aggregate(load_entries())).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            body = HTML_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt: str, *args) -> None:
            pass

    srv = HTTPServer((host, port), Handler)
    print(f"RichPlugin Dashboard running at http://{host}:{port}  (Ctrl+C to stop)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


def main() -> None:
    ap = argparse.ArgumentParser(description="RichPlugin Worker & Model Dashboard")
    ap.add_argument("--stats", action="store_true", help="Print model leaderboard in terminal")
    ap.add_argument("--serve", action="store_true", help="Serve web dashboard")
    ap.add_argument("--host", default="127.0.0.1", help="Bind host (use 0.0.0.0 for self-hosting)")
    ap.add_argument("--port", type=int, default=8787, help="Bind port (default 8787)")
    args = ap.parse_args()

    if args.serve:
        serve_dashboard(args.host, args.port)
    else:
        print_terminal_stats()


if __name__ == "__main__":
    main()

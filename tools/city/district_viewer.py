"""Generate zero-CDN offline 4-stage & weakest-views-first comparison viewer."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

FOUR_STAGES = (
    ("released", "1. Released Condition"),
    ("functional_microdetail", "2. Functional Build + Micro-Detail"),
    ("aged_surfaces", "3. Aged Surfaces & Weathering"),
    ("final_occupied", "4. Final Occupied Setting"),
)


def _safe_rel(target: Path, base: Path) -> str:
    try:
        return target.resolve().relative_to(base.resolve()).as_posix()
    except ValueError:
        return target.as_posix()


def build_comparison_viewer(
    run_dir: Path,
    plan: Dict[str, Any],
    manifest: Dict[str, Any],
    findings: Dict[str, Dict[str, Any]],
    review: Optional[Dict[str, Any]] = None,
    stages: Optional[Dict[str, Any]] = None,
    out_path: Optional[Path] = None,
) -> Path:
    """Write a self-contained zero-CDN HTML review page with weakest views first."""
    out = out_path or (run_dir / "comparison-review.html")
    out.parent.mkdir(parents=True, exist_ok=True)

    captures_dir = run_dir / "captures"
    weakest_rows: List[Dict[str, str]] = []
    if review and isinstance(review.get("weakest"), dict):
        for bucket, mapping in review["weakest"].items():
            if not isinstance(mapping, dict):
                continue
            for filename, critique in mapping.items():
                weakest_rows.append(
                    {
                        "bucket": bucket,
                        "filename": filename,
                        "critique": str(critique or ""),
                        "src": _safe_rel(captures_dir / filename, out.parent),
                    }
                )

    detail_rows: List[Dict[str, str]] = []
    for name in sorted(manifest.get("captured", {})):
        if "-detail_" in name and name.endswith(".png"):
            detail_rows.append(
                {
                    "filename": name,
                    "src": _safe_rel(captures_dir / name, out.parent),
                }
            )

    all_captures: List[Dict[str, str]] = []
    for name, digest in sorted(manifest.get("captured", {}).items()):
        all_captures.append(
            {
                "filename": name,
                "sha256": digest,
                "src": _safe_rel(captures_dir / name, out.parent),
            }
        )

    stage_sets: List[Dict[str, Any]] = []
    if stages and isinstance(stages.get("cameras"), list):
        for cam in stages["cameras"]:
            states = {}
            for key, label in FOUR_STAGES:
                rel = (cam.get("states") or {}).get(key, "")
                if rel:
                    states[key] = {
                        "label": label,
                        "src": _safe_rel(run_dir / rel, out.parent),
                    }
            stage_sets.append(
                {
                    "cameraId": cam.get("cameraId", ""),
                    "phase": cam.get("phase", "day"),
                    "weather": cam.get("weather", "clear"),
                    "preset": cam.get("preset", "Epic"),
                    "notes": cam.get("notes", ""),
                    "states": states,
                }
            )

    payload = {
        "area": plan.get("area", ""),
        "scopeMode": plan.get("scopeMode", "district"),
        "commit": manifest.get("commit", ""),
        "required": manifest.get("required", 0),
        "capturedCount": len(manifest.get("captured", {})),
        "errors": manifest.get("errors", {}),
        "weakest": weakest_rows,
        "details": detail_rows,
        "stages": stage_sets,
        "findings": list(findings.values()),
        "captures": all_captures,
        "stageLabels": dict(FOUR_STAGES),
    }

    title = f"District Comparison Review — {plan.get('area', 'District')} ({plan.get('scopeMode', 'district')})"
    data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")

    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{html.escape(title)}</title>
<style>
  :root {{ --bg:#141619; --panel:#1e2228; --text:#e8ecf1; --muted:#9aa5b4; --accent:#d99b43; --bad:#e05a5a; --ok:#56b881; --border:#2e3440; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:system-ui,-apple-system,Segoe UI,sans-serif; background:var(--bg); color:var(--text); }}
  header {{ padding:16px 24px; background:var(--panel); border-bottom:1px solid var(--border); display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px; }}
  h1 {{ margin:0; font-size:18px; }}
  .meta {{ color:var(--muted); font-size:13px; }}
  nav {{ display:flex; gap:8px; padding:12px 24px; background:#181b20; border-bottom:1px solid var(--border); flex-wrap:wrap; }}
  button.tab {{ background:var(--panel); color:var(--text); border:1px solid var(--border); padding:8px 14px; border-radius:6px; cursor:pointer; font-size:13px; }}
  button.tab.active {{ border-color:var(--accent); color:var(--accent); }}
  main {{ padding:20px 24px; max-width:1440px; margin:0 auto; }}
  .panel {{ display:none; }}
  .panel.active {{ display:block; }}
  .grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(320px,1fr)); gap:16px; }}
  .card {{ background:var(--panel); border:1px solid var(--border); border-radius:8px; overflow:hidden; }}
  .card img {{ width:100%; height:220px; object-fit:cover; display:block; background:#0d0f12; }}
  .card-body {{ padding:12px; font-size:13px; }}
  .badge {{ display:inline-block; padding:2px 8px; border-radius:99px; font-size:11px; background:#2a303c; color:var(--accent); margin-right:6px; }}
  .badge.bad {{ color:#fff; background:var(--bad); }}
  .badge.ok {{ color:#0d1a12; background:var(--ok); }}
  table {{ width:100%; border-collapse:collapse; font-size:13px; background:var(--panel); border:1px solid var(--border); }}
  th, td {{ padding:10px 12px; border-bottom:1px solid var(--border); text-align:left; vertical-align:top; }}
  th {{ color:var(--muted); font-weight:600; }}
  .stage-grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(260px,1fr)); gap:12px; margin-top:10px; }}
  .controls {{ display:flex; gap:10px; align-items:center; margin-bottom:14px; flex-wrap:wrap; }}
  input, select {{ background:var(--panel); color:var(--text); border:1px solid var(--border); padding:6px 10px; border-radius:6px; font-size:13px; }}
  a {{ color:var(--accent); }}
</style>
</head>
<body>
<header>
  <div>
    <h1>{html.escape(title)}</h1>
    <div class="meta">Commit: <code>{html.escape(str(manifest.get("commit", ""))[:12])}</code> &middot; Captured: {len(manifest.get("captured", {}))}/{manifest.get("required", 0)} &middot; Open Findings: {len(findings)}</div>
  </div>
</header>
<nav>
  <button class="tab active" data-tab="weakest">Weakest Views First ({len(weakest_rows)})</button>
  <button class="tab" data-tab="stages">4-Stage Comparisons ({len(stage_sets)})</button>
  <button class="tab" data-tab="details">Close Inspection 0.5–3 m ({len(detail_rows)})</button>
  <button class="tab" data-tab="findings">Findings &amp; Errors ({len(findings) + len(manifest.get("errors", {}))})</button>
  <button class="tab" data-tab="evidence">Original Evidence ({len(all_captures)})</button>
</nav>
<main>
  <section id="tab-weakest" class="panel active"></section>
  <section id="tab-stages" class="panel"></section>
  <section id="tab-details" class="panel"></section>
  <section id="tab-findings" class="panel"></section>
  <section id="tab-evidence" class="panel"></section>
</main>
<script>
const DATA = {data_json};
function esc(s) {{ return String(s || "").replace(/[&<>"]/g, c => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}})[c]); }}
document.querySelectorAll("button.tab").forEach(btn => {{
  btn.addEventListener("click", () => {{
    document.querySelectorAll("button.tab").forEach(b => b.classList.remove("active"));
    document.querySelectorAll("section.panel").forEach(p => p.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById("tab-" + btn.dataset.tab).classList.add("active");
  }});
}});

function renderWeakest() {{
  const el = document.getElementById("tab-weakest");
  if (!DATA.weakest.length) {{
    el.innerHTML = "<p class='meta'>No weakest views recorded yet in review.json. Populate the weakest streets, architecture, interior, repetition, transition, and openSpace slots before sign-off.</p>";
    return;
  }}
  el.innerHTML = "<div class='grid'>" + DATA.weakest.map(w => `
    <div class="card">
      <a href="${{esc(w.src)}}" target="_blank"><img src="${{esc(w.src)}}" alt="${{esc(w.filename)}}"></a>
      <div class="card-body">
        <div><span class="badge">${{esc(w.bucket)}}</span> <strong>${{esc(w.filename)}}</strong></div>
        <p>${{esc(w.critique)}}</p>
      </div>
    </div>`).join("") + "</div>";
}}

function renderStages() {{
  const el = document.getElementById("tab-stages");
  if (!DATA.stages.length) {{
    el.innerHTML = "<p class='meta'>No four-stage comparison sets registered yet. Supply stages.json with matched released, functional_microdetail, aged_surfaces, and final_occupied captures.</p>";
    return;
  }}
  const phases = ["all", ...new Set(DATA.stages.map(s => s.phase))];
  el.innerHTML = `<div class="controls"><label>Lighting Phase: <select id="phaseFilter">${{phases.map(p => `<option value="${{esc(p)}}">${{esc(p)}}</option>`).join("")}}</select></label></div><div id="stageList"></div>`;
  const draw = () => {{
    const phase = document.getElementById("phaseFilter").value;
    const rows = DATA.stages.filter(s => phase === "all" || s.phase === phase);
    document.getElementById("stageList").innerHTML = rows.map(s => `
      <div class="card" style="margin-bottom:16px;padding:14px;">
        <div><strong>${{esc(s.cameraId)}}</strong> <span class="badge">${{esc(s.phase)}}</span> <span class="badge">${{esc(s.weather)}}</span> <span class="badge">${{esc(s.preset)}}</span></div>
        <div class="meta" style="margin-top:4px;">${{esc(s.notes)}}</div>
        <div class="stage-grid">${{Object.entries(DATA.stageLabels).map(([k, lbl]) => {{
          const st = s.states[k];
          return st ? `<div class="card"><a href="${{esc(st.src)}}" target="_blank"><img src="${{esc(st.src)}}" alt="${{esc(lbl)}}"></a><div class="card-body">${{esc(lbl)}}</div></div>` : `<div class="card"><div class="card-body meta">${{esc(lbl)}} — missing</div></div>`;
        }}).join("")}}</div>
      </div>`).join("");
  }};
  document.getElementById("phaseFilter").addEventListener("change", draw);
  draw();
}}

function renderDetails() {{
  const el = document.getElementById("tab-details");
  if (!DATA.details.length) {{ el.innerHTML = "<p class='meta'>No 0.5–3 m close inspection captures found.</p>"; return; }}
  el.innerHTML = "<div class='grid'>" + DATA.details.map(d => `
    <div class="card"><a href="${{esc(d.src)}}" target="_blank"><img src="${{esc(d.src)}}" alt="${{esc(d.filename)}}"></a><div class="card-body"><strong>${{esc(d.filename)}}</strong></div></div>`).join("") + "</div>";
}}

function renderFindings() {{
  const el = document.getElementById("tab-findings");
  const errRows = Object.entries(DATA.errors || {{}}).map(([k, v]) => `<tr><td><span class="badge bad">CAPTURE ERROR</span></td><td>${{esc(k)}}</td><td>${{esc(v)}}</td><td>—</td></tr>`);
  const fRows = DATA.findings.map(f => `<tr><td><span class="badge">${{esc(f.severity)}}</span></td><td>${{esc(f.id)}} · ${{esc(f.location)}}</td><td>${{esc(f.summary)}}</td><td>${{esc(f.owner)}} (${{esc(f.status || "open")}})</td></tr>`);
  if (!errRows.length && !fRows.length) {{ el.innerHTML = "<p class='meta'>No open findings or capture errors.</p>"; return; }}
  el.innerHTML = `<table><thead><tr><th>Severity</th><th>ID / Location</th><th>Summary</th><th>Owner / Status</th></tr></thead><tbody>${{errRows.join("") + fRows.join("")}}</tbody></table>`;
}}

function renderEvidence() {{
  const el = document.getElementById("tab-evidence");
  el.innerHTML = `<div class="controls"><input id="evFilter" placeholder="Filter filename..." style="min-width:260px;"></div><div id="evTable"></div>`;
  const draw = () => {{
    const q = document.getElementById("evFilter").value.toLowerCase();
    const rows = DATA.captures.filter(c => c.filename.toLowerCase().includes(q));
    document.getElementById("evTable").innerHTML = `<table><thead><tr><th>Asset</th><th>SHA-256</th></tr></thead><tbody>${{rows.map(c => `<tr><td><a href="${{esc(c.src)}}" target="_blank">${{esc(c.filename)}}</a></td><td><code>${{esc(c.sha256)}}</code></td></tr>`).join("")}}</tbody></table>`;
  }};
  document.getElementById("evFilter").addEventListener("input", draw);
  draw();
}}

renderWeakest(); renderStages(); renderDetails(); renderFindings(); renderEvidence();
</script>
</body>
</html>
"""
    out.write_text(doc, encoding="utf8")
    return out

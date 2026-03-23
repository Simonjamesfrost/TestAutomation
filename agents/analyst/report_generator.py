"""
Generates a self-contained HTML evidence report from Surefire XML results
and screenshots captured by ScreenshotListener.

All screenshots are base64-encoded and embedded directly in the HTML —
the output is a single portable file that can be zipped and shared with
no external dependencies (no CDN, no server).

Colour coding:
  PASS   → green
  FAIL   → red
  ERROR  → red
  SKIP   → grey

Usage:
    from agents.analyst.report_generator import generate_report
    zip_path = generate_report(suites, screenshot_dir, output_dir, sut_name)
"""

from __future__ import annotations

import base64
import shutil
import zipfile
from datetime import datetime
from pathlib import Path

from .surefire_parser import SuiteResult, TestStatus

_STATUS_COLOUR = {
    TestStatus.PASSED: "#22c55e",   # green
    TestStatus.FAILED: "#ef4444",   # red
    TestStatus.ERROR:  "#ef4444",   # red
    TestStatus.SKIPPED: "#9ca3af",  # grey
}

_STATUS_LABEL = {
    TestStatus.PASSED:  "PASS",
    TestStatus.FAILED:  "FAIL",
    TestStatus.ERROR:   "ERROR",
    TestStatus.SKIPPED: "SKIP",
}


def _encode_image(path: Path) -> str | None:
    if path.exists():
        return base64.b64encode(path.read_bytes()).decode("utf-8")
    return None


def _find_screenshot(screenshot_dir: Path, class_name: str, test_name: str, status: TestStatus) -> str | None:
    simple_class = class_name.split(".")[-1]
    status_label = _STATUS_LABEL[status]
    filename = f"{simple_class}_{test_name}_{status_label}.png"
    encoded = _encode_image(screenshot_dir / filename)
    return encoded


def _summary_bar(suites: list[SuiteResult]) -> tuple[int, int, int, int]:
    total = sum(s.total for s in suites)
    passed = sum(s.passed for s in suites)
    failed = sum(s.failures + s.errors for s in suites)
    skipped = sum(s.skipped for s in suites)
    return total, passed, failed, skipped


def _render_html(
    suites: list[SuiteResult],
    screenshot_dir: Path,
    sut_name: str,
    generated_at: str,
) -> str:
    total, passed, failed, skipped = _summary_bar(suites)
    pass_pct = round((passed / total * 100) if total else 0, 1)

    rows_html = []
    for suite in suites:
        for test in suite.tests:
            colour = _STATUS_COLOUR[test.status]
            label  = _STATUS_LABEL[test.status]
            simple = test.class_name.split(".")[-1]
            img_b64 = _find_screenshot(screenshot_dir, test.class_name, test.test_name, test.status)

            img_tag = (
                f'<img src="data:image/png;base64,{img_b64}" '
                f'style="max-width:100%;border-radius:4px;margin-top:8px;" '
                f'alt="screenshot" loading="lazy">'
                if img_b64 else
                '<span style="color:#9ca3af;font-size:0.8rem;">No screenshot</span>'
            )

            failure_block = ""
            if test.failure_message:
                msg = test.failure_message.replace("<", "&lt;").replace(">", "&gt;")
                failure_block = f'<pre style="margin:6px 0 0;font-size:0.75rem;color:#fca5a5;white-space:pre-wrap;">{msg}</pre>'

            rows_html.append(f"""
        <tr onclick="this.querySelector('.detail').classList.toggle('open')"
            style="cursor:pointer;border-bottom:1px solid #1e293b;">
          <td style="padding:10px 12px;">
            <span style="display:inline-block;background:{colour};color:#fff;
                         font-size:0.75rem;font-weight:700;padding:2px 8px;
                         border-radius:4px;min-width:44px;text-align:center;">{label}</span>
          </td>
          <td style="padding:10px 12px;color:#94a3b8;font-size:0.85rem;">{simple}</td>
          <td style="padding:10px 12px;font-weight:500;">{test.test_name}</td>
          <td style="padding:10px 12px;color:#64748b;font-size:0.85rem;">{test.duration_s:.2f}s</td>
          <td style="padding:10px 0;max-width:0;">
            <div class="detail" style="display:none;padding:8px 12px;background:#0f172a;border-radius:6px;margin:4px 12px;">
              {failure_block}
              {img_tag}
            </div>
          </td>
        </tr>""")

    rows = "\n".join(rows_html)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Test Report — {sut_name}</title>
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{ font-family: system-ui, -apple-system, sans-serif; background: #0f172a; color: #f1f5f9; }}
    header {{ background: #1e293b; padding: 1.5rem 2rem; border-bottom: 1px solid #334155; }}
    header h1 {{ font-size: 1.4rem; font-weight: 700; }}
    header p  {{ color: #64748b; font-size: 0.85rem; margin-top: 4px; }}
    .summary {{ display: flex; gap: 1rem; padding: 1.5rem 2rem; flex-wrap: wrap; }}
    .stat {{ background: #1e293b; border-radius: 8px; padding: 1rem 1.5rem; flex: 1; min-width: 120px; }}
    .stat .num {{ font-size: 2rem; font-weight: 800; }}
    .stat .lbl {{ font-size: 0.8rem; color: #64748b; text-transform: uppercase; letter-spacing: .05em; margin-top: 2px; }}
    .progress {{ height: 6px; background: #1e293b; margin: 0 2rem 1.5rem; border-radius: 3px; overflow: hidden; }}
    .progress-bar {{ height: 100%; background: #22c55e; border-radius: 3px; transition: width .4s; }}
    table {{ width: 100%; border-collapse: collapse; }}
    thead th {{ padding: 10px 12px; text-align: left; font-size: 0.75rem;
                text-transform: uppercase; letter-spacing: .06em; color: #64748b;
                background: #1e293b; border-bottom: 1px solid #334155; }}
    .detail {{ overflow: hidden; }}
    .detail.open {{ display: block !important; }}
    tr:hover {{ background: rgba(255,255,255,0.02); }}
    .table-wrap {{ margin: 0 2rem 2rem; border: 1px solid #1e293b; border-radius: 8px; overflow: hidden; }}
  </style>
</head>
<body>
  <header>
    <h1>Test Evidence Report — {sut_name}</h1>
    <p>Generated {generated_at} &nbsp;·&nbsp; Click any row to expand screenshot</p>
  </header>

  <div class="summary">
    <div class="stat"><div class="num">{total}</div><div class="lbl">Total</div></div>
    <div class="stat"><div class="num" style="color:#22c55e">{passed}</div><div class="lbl">Passed</div></div>
    <div class="stat"><div class="num" style="color:#ef4444">{failed}</div><div class="lbl">Failed</div></div>
    <div class="stat"><div class="num" style="color:#9ca3af">{skipped}</div><div class="lbl">Skipped</div></div>
    <div class="stat"><div class="num" style="color:{'#22c55e' if pass_pct == 100 else '#f59e0b' if pass_pct >= 80 else '#ef4444'}">{pass_pct}%</div><div class="lbl">Pass rate</div></div>
  </div>

  <div class="progress">
    <div class="progress-bar" style="width:{pass_pct}%"></div>
  </div>

  <div class="table-wrap">
    <table>
      <thead>
        <tr>
          <th style="width:80px">Status</th>
          <th>Class</th>
          <th>Test</th>
          <th style="width:80px">Duration</th>
          <th></th>
        </tr>
      </thead>
      <tbody>
        {rows}
      </tbody>
    </table>
  </div>
</body>
</html>"""


def generate_report(
    suites: list[SuiteResult],
    screenshot_dir: str,
    output_dir: str,
    sut_name: str,
) -> str:
    """
    Build the HTML report and zip it.

    Returns the path to the .zip file.
    """
    ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    generated_at = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    html = _render_html(suites, Path(screenshot_dir), sut_name, generated_at)

    html_path = out / "index.html"
    html_path.write_text(html, encoding="utf-8")

    zip_path = out.parent / f"test_report_{sut_name}_{ts}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(html_path, arcname="index.html")

    # Tidy up the staging directory
    shutil.rmtree(out)

    return str(zip_path)

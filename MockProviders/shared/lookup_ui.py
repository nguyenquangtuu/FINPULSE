from __future__ import annotations

import json
from typing import List, Tuple


def render_lookup_page(
    *,
    provider_name: str,
    subtitle: str,
    protocol_badge: str,
    accent_color: str,
    input_label: str,
    input_placeholder: str,
    sample_items: List[Tuple[str, str]],
    lookup_url_template: str,
    protocol_hint: str,
) -> str:
    """Renders a clean, minimal, dependency-free HTML lookup page for a mock external provider."""
    samples_js = json.dumps([{"code": code, "label": lbl} for code, lbl in sample_items], ensure_ascii=False)
    default_code = sample_items[0][0] if sample_items else ""

    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{provider_name} — Cổng Tra cứu Ảo</title>
  <style>
    * {{ box-sizing: border-box; font-family: system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif; }}
    body {{ margin: 0; background: #f8fafc; color: #0f172a; padding: 28px 16px; }}
    .wrap {{ max-width: 780px; margin: 0 auto; }}
    .card {{ background: #ffffff; border: 1px solid #e2e8f0; border-radius: 12px; padding: 20px 22px; box-shadow: 0 1px 2px rgba(15,23,42,0.04); margin-bottom: 16px; }}
    .top {{ display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; border-bottom: 1px solid #f1f5f9; padding-bottom: 14px; margin-bottom: 14px; }}
    .brand {{ display: flex; align-items: center; gap: 10px; }}
    .dot {{ width: 12px; height: 12px; border-radius: 999px; background: {accent_color}; }}
    h1 {{ font-size: 18px; margin: 0; }}
    .sub {{ font-size: 12.5px; color: #64748b; margin-top: 3px; }}
    .badge {{ font-size: 11px; font-weight: 600; padding: 4px 10px; border-radius: 999px; background: #f1f5f9; color: #334155; border: 1px solid #cbd5e1; }}
    .nav {{ display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 14px; font-size: 12px; }}
    .nav a {{ color: #475569; text-decoration: none; padding: 4px 10px; border-radius: 6px; background: #e2e8f0; }}
    .nav a:hover {{ background: #cbd5e1; color: #0f172a; }}
    label {{ display: block; font-size: 12.5px; font-weight: 600; color: #334155; margin-bottom: 6px; }}
    .row {{ display: flex; gap: 8px; }}
    input {{ flex: 1; padding: 9px 12px; font-size: 13.5px; border: 1px solid #cbd5e1; border-radius: 8px; outline: none; }}
    input:focus {{ border-color: {accent_color}; }}
    button.primary {{ background: {accent_color}; color: #fff; border: none; border-radius: 8px; padding: 9px 16px; font-size: 13px; font-weight: 600; cursor: pointer; }}
    button.primary:hover {{ opacity: 0.92; }}
    .samples {{ display: flex; gap: 6px; flex-wrap: wrap; margin-top: 10px; align-items: center; }}
    .samples span {{ font-size: 11.5px; color: #64748b; }}
    .chip {{ font-size: 11.5px; background: #f8fafc; border: 1px solid #cbd5e1; border-radius: 6px; padding: 4px 8px; cursor: pointer; color: #1e293b; }}
    .chip:hover {{ border-color: {accent_color}; color: {accent_color}; }}
    .hint {{ font-size: 11.5px; color: #475569; background: #f8fafc; border: 1px dashed #cbd5e1; border-radius: 8px; padding: 9px 12px; margin-top: 12px; }}
    pre {{ background: #0f172a; color: #e2e8f0; padding: 14px; border-radius: 8px; font-size: 12px; overflow-x: auto; margin: 10px 0 0; line-height: 1.5; }}
    .summary {{ font-size: 13px; padding: 10px 12px; border-radius: 8px; background: #f1f5f9; margin-bottom: 8px; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; }}
    .err {{ background: #fef2f2; color: #b91c1c; border: 1px solid #fecaca; }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="nav">
      <a href="http://localhost:9101">⚡ EVN (:9101)</a>
      <a href="http://localhost:9102">💧 SAWACO (:9102)</a>
      <a href="http://localhost:9103">🌐 FPT Telecom (:9103)</a>
      <a href="http://localhost:9104">🏦 OpenBank & Ví (:9104)</a>
    </div>

    <div class="card">
      <div class="top">
        <div class="brand">
          <span class="dot"></span>
          <div>
            <h1>{provider_name}</h1>
            <div class="sub">{subtitle}</div>
          </div>
        </div>
        <span class="badge">{protocol_badge}</span>
      </div>

      <form id="lookupForm">
        <label for="codeInput">{input_label}</label>
        <div class="row">
          <input id="codeInput" type="text" value="{default_code}" placeholder="{input_placeholder}" required />
          <button type="submit" class="primary">Tra cứu</button>
        </div>
      </form>

      <div class="samples" id="sampleBar">
        <span>Mã mẫu có sẵn:</span>
      </div>

      <div class="hint">
        <strong>Giao thức API kết nối với FINPULSE:</strong> {protocol_hint}
        &nbsp;•&nbsp; <a href="/docs" target="_blank" style="color:{accent_color};">Swagger /docs</a>
      </div>
    </div>

    <div class="card" id="resultCard" style="display:none;">
      <div id="summaryBox" class="summary"></div>
      <pre id="rawOutput"></pre>
    </div>
  </div>

  <script>
    const SAMPLES = {samples_js};
    const URL_TPL = {json.dumps(lookup_url_template)};
    const sampleBar = document.getElementById('sampleBar');
    const codeInput = document.getElementById('codeInput');
    const resultCard = document.getElementById('resultCard');
    const summaryBox = document.getElementById('summaryBox');
    const rawOutput = document.getElementById('rawOutput');

    SAMPLES.forEach((s) => {{
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'chip';
      btn.textContent = s.code + ' (' + s.label + ')';
      btn.onclick = () => {{
        codeInput.value = s.code;
        doLookup();
      }};
      sampleBar.appendChild(btn);
    }});

    async function doLookup() {{
      const code = codeInput.value.trim();
      if (!code) return;
      resultCard.style.display = 'block';
      summaryBox.className = 'summary';
      summaryBox.textContent = 'Đang truy vấn dữ liệu...';
      rawOutput.textContent = '';
      try {{
        const url = URL_TPL.replace('{{code}}', encodeURIComponent(code));
        const res = await fetch(url);
        const ctype = res.headers.get('content-type') || '';
        const text = await res.text();
        if (!res.ok) {{
          summaryBox.className = 'summary err';
          summaryBox.textContent = 'Không tìm thấy dữ liệu (' + res.status + ')';
          rawOutput.textContent = text;
          return;
        }}
        summaryBox.textContent = 'Kết quả tra cứu mã: ' + code + ' (HTTP ' + res.status + ')';
        if (ctype.includes('json')) {{
          rawOutput.textContent = JSON.stringify(JSON.parse(text), null, 2);
        }} else {{
          rawOutput.textContent = text;
        }}
      }} catch (err) {{
        summaryBox.className = 'summary err';
        summaryBox.textContent = 'Lỗi kết nối: ' + err.message;
      }}
    }}

    document.getElementById('lookupForm').addEventListener('submit', (e) => {{
      e.preventDefault();
      doLookup();
    }});

    if (codeInput.value) doLookup();
  </script>
</body>
</html>"""

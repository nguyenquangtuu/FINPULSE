from __future__ import annotations

import json
from typing import Any, Dict, List, Optional


PORTAL_LINKS = [
    {"key": "evn", "name": "EVN CMIS", "sub": "Điện lực · :9101", "url": "http://localhost:9101", "color": "#D97706"},
    {"key": "sawaco", "name": "SAWACO Billing", "sub": "Cấp nước · :9102", "url": "http://localhost:9102", "color": "#0891B2"},
    {"key": "fpt", "name": "FPT Telecom CRM", "sub": "Viễn thông · :9103", "url": "http://localhost:9103", "color": "#EA580C"},
    {"key": "openbank", "name": "OpenBank Core", "sub": "Ngân hàng & Ví · :9104", "url": "http://localhost:9104", "color": "#2563EB"},
]


def render_admin_portal(
    *,
    portal_key: str,
    brand_name: str,
    brand_sub: str,
    brand_short: str,
    accent_color: str,
    mode: str,  # "BILLING" | "BANKING"
    entity_label: str,
    item_label: str,
    add_entity_title: str,
    add_entity_fields: List[Dict[str, Any]],
    add_entity_endpoint: str,
    add_item_title: str,
    add_item_fields: List[Dict[str, Any]],
    add_item_endpoint_tpl: str,
    toggle_item_endpoint_tpl: Optional[str],
    lookup_url_tpl: str,
    protocol_name: str,
    protocol_steps: List[str],
    raw_format: str = "JSON",
) -> str:
    """Renders a modern, dependency-free Admin Portal for a partner service."""
    cfg = {
        "portalKey": portal_key,
        "brandName": brand_name,
        "brandSub": brand_sub,
        "accentColor": accent_color,
        "mode": mode,
        "entityLabel": entity_label,
        "itemLabel": item_label,
        "addEntityTitle": add_entity_title,
        "addEntityFields": add_entity_fields,
        "addEntityEndpoint": add_entity_endpoint,
        "addItemTitle": add_item_title,
        "addItemFields": add_item_fields,
        "addItemEndpointTpl": add_item_endpoint_tpl,
        "toggleItemEndpointTpl": toggle_item_endpoint_tpl,
        "lookupUrlTpl": lookup_url_tpl,
        "protocolName": protocol_name,
        "protocolSteps": protocol_steps,
        "rawFormat": raw_format,
    }
    cfg_json = json.dumps(cfg, ensure_ascii=False)

    switcher_html = []
    for p in PORTAL_LINKS:
        is_cur = p["key"] == portal_key
        cls = "portal-link active" if is_cur else "portal-link"
        switcher_html.append(
            f'<a class="{cls}" href="{p["url"]}">'
            f'<span class="pdot" style="background:{p["color"]}"></span>'
            f'<span class="plink-text"><strong>{p["name"]}</strong><small>{p["sub"]}</small></span>'
            f'</a>'
        )
    switcher_block = "\n".join(switcher_html)

    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{brand_name} — Quản trị hệ thống</title>
  <style>
    :root {{
      --accent: {accent_color};
      --bg: #f4f6f9;
      --surface: #ffffff;
      --elevated: #f8fafc;
      --border: #e2e8f0;
      --border-soft: #eef2f6;
      --text: #0f172a;
      --text-2: #475569;
      --text-3: #64748b;
      --pos: #059669;
      --pos-bg: #ecfdf5;
      --warn: #d97706;
      --warn-bg: #fffbeb;
      --neg: #dc2626;
      --neg-bg: #fef2f2;
      --radius: 10px;
    }}
    * {{ box-sizing: border-box; font-family: 'Inter', system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif; }}
    html, body {{ margin: 0; padding: 0; background: var(--bg); color: var(--text); height: 100%; }}
    .layout {{ display: flex; min-height: 100vh; }}

    /* Sidebar */
    .sidebar {{
      width: 248px; flex-shrink: 0; background: var(--surface); border-right: 1px solid var(--border);
      display: flex; flex-direction: column; justify-content: space-between; padding: 18px 14px;
    }}
    .brand-box {{ display: flex; align-items: center; gap: 11px; padding: 4px 6px 16px; border-bottom: 1px solid var(--border-soft); margin-bottom: 14px; }}
    .brand-mark {{
      width: 38px; height: 38px; border-radius: 10px; background: var(--accent); color: #fff;
      display: flex; align-items: center; justify-content: center; font-weight: 800; font-size: 13px; letter-spacing: 0.4px;
      box-shadow: 0 2px 6px rgba(15,23,42,0.12); flex-shrink: 0;
    }}
    .brand-title {{ font-size: 14.5px; font-weight: 700; line-height: 1.25; color: var(--text); }}
    .brand-sub {{ font-size: 11px; color: var(--text-3); margin-top: 2px; display: flex; align-items: center; gap: 6px; }}
    .env-pill {{ font-size: 9.5px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.4px; padding: 1px 6px; border-radius: 999px; background: var(--elevated); border: 1px solid var(--border); color: var(--text-2); }}

    .nav-section {{ font-size: 10.5px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.6px; color: var(--text-3); padding: 8px 10px 6px; }}
    .nav-btn {{
      width: 100%; display: flex; align-items: center; gap: 10px; padding: 9px 11px; border-radius: 8px;
      border: none; background: transparent; color: var(--text-2); font-size: 13px; font-weight: 600;
      cursor: pointer; text-align: left; transition: all 0.14s ease; margin-bottom: 3px;
    }}
    .nav-btn:hover {{ background: var(--elevated); color: var(--text); }}
    .nav-btn.active {{ background: color-mix(in srgb, var(--accent) 11%, transparent); color: var(--accent); }}
    .nav-btn svg {{ width: 16px; height: 16px; flex-shrink: 0; }}

    .switcher {{ border-top: 1px solid var(--border-soft); padding-top: 12px; margin-top: 12px; }}
    .portal-link {{
      display: flex; align-items: center; gap: 9px; padding: 7px 9px; border-radius: 8px; text-decoration: none;
      color: var(--text-2); transition: background 0.12s; margin-bottom: 2px;
    }}
    .portal-link:hover {{ background: var(--elevated); color: var(--text); }}
    .portal-link.active {{ background: var(--elevated); color: var(--text); border: 1px solid var(--border); }}
    .pdot {{ width: 8px; height: 8px; border-radius: 999px; flex-shrink: 0; }}
    .plink-text {{ display: flex; flex-direction: column; min-width: 0; }}
    .plink-text strong {{ font-size: 12px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
    .plink-text small {{ font-size: 10.5px; color: var(--text-3); }}

    /* Main */
    .main {{ flex: 1; min-width: 0; display: flex; flex-direction: column; }}
    .topbar {{
      background: var(--surface); border-bottom: 1px solid var(--border); padding: 14px 24px;
      display: flex; align-items: center; justify-content: space-between; gap: 14px; flex-wrap: wrap;
    }}
    .topbar-left h1 {{ font-size: 17px; font-weight: 700; margin: 0; }}
    .topbar-left p {{ font-size: 12px; color: var(--text-3); margin: 3px 0 0; }}
    .topbar-actions {{ display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }}
    .search-box {{ position: relative; }}
    .search-box input {{
      width: 240px; padding: 8px 12px 8px 32px; font-size: 12.5px; border: 1px solid var(--border);
      border-radius: 8px; background: var(--elevated); color: var(--text); outline: none; transition: border-color 0.14s;
    }}
    .search-box input:focus {{ border-color: var(--accent); background: #fff; }}
    .search-box svg {{ position: absolute; left: 10px; top: 50%; transform: translateY(-50%); width: 14px; height: 14px; color: var(--text-3); pointer-events: none; }}

    .btn {{
      display: inline-flex; align-items: center; gap: 6px; padding: 8px 13px; border-radius: 8px;
      font-size: 12.5px; font-weight: 600; cursor: pointer; border: 1px solid var(--border);
      background: var(--surface); color: var(--text); transition: all 0.12s; text-decoration: none;
    }}
    .btn:hover {{ background: var(--elevated); }}
    .btn.primary {{ background: var(--accent); border-color: var(--accent); color: #fff; }}
    .btn.primary:hover {{ opacity: 0.92; }}
    .btn.sm {{ padding: 5px 10px; font-size: 11.5px; border-radius: 6px; }}
    .btn.pos {{ background: var(--pos-bg); color: var(--pos); border-color: #a7f3d0; }}
    .btn.pos:hover {{ background: #d1fae5; }}
    .btn.ghost-warn {{ background: var(--warn-bg); color: var(--warn); border-color: #fde68a; }}
    .btn.ghost-warn:hover {{ background: #fef3c7; }}
    .btn:disabled {{ opacity: 0.55; cursor: not-allowed; }}

    .content {{ padding: 20px 24px 32px; max-width: 1380px; width: 100%; }}

    /* KPI row */
    .kpi-grid {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; margin-bottom: 18px; }}
    .kpi-card {{
      background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius);
      padding: 15px 16px; display: flex; flex-direction: column; gap: 4px;
    }}
    .kpi-label {{ font-size: 11.5px; font-weight: 600; color: var(--text-3); }}
    .kpi-val {{ font-size: 21px; font-weight: 800; letter-spacing: -0.3px; font-variant-numeric: tabular-nums; color: var(--text); }}
    .kpi-val.warning {{ color: var(--warn); }}
    .kpi-val.accent {{ color: var(--accent); }}
    .kpi-val.positive {{ color: var(--pos); }}
    .kpi-sub {{ font-size: 11px; color: var(--text-3); }}

    /* Master-Detail Workspace */
    .workspace {{ display: grid; grid-template-columns: 350px minmax(0, 1fr); gap: 16px; align-items: start; }}
    .panel {{ background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); overflow: hidden; }}
    .panel-head {{
      padding: 13px 16px; border-bottom: 1px solid var(--border-soft);
      display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap;
    }}
    .panel-head h2 {{ font-size: 13.5px; font-weight: 700; margin: 0; }}
    .panel-head small {{ font-size: 11.5px; color: var(--text-3); }}

    .entity-list {{ max-height: 580px; overflow-y: auto; }}
    .entity-row {{
      width: 100%; text-align: left; border: none; background: transparent; cursor: pointer;
      padding: 13px 16px; border-bottom: 1px solid var(--border-soft);
      display: flex; align-items: flex-start; justify-content: space-between; gap: 10px;
      border-left: 3px solid transparent; transition: all 0.12s;
    }}
    .entity-row:last-child {{ border-bottom: none; }}
    .entity-row:hover {{ background: var(--elevated); }}
    .entity-row.selected {{ background: color-mix(in srgb, var(--accent) 6%, #ffffff); border-left-color: var(--accent); }}
    .entity-title {{ font-size: 13px; font-weight: 700; color: var(--text); }}
    .entity-code {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11px; color: var(--text-3); margin-top: 2px; }}
    .entity-sub {{ font-size: 11.5px; color: var(--text-2); margin-top: 3px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 210px; }}

    .badge {{
      display: inline-flex; align-items: center; gap: 5px; font-size: 11px; font-weight: 600;
      padding: 3px 8px; border-radius: 999px; white-space: nowrap; flex-shrink: 0;
    }}
    .badge.positive {{ background: var(--pos-bg); color: var(--pos); }}
    .badge.warning {{ background: var(--warn-bg); color: var(--warn); }}
    .badge.negative {{ background: var(--neg-bg); color: var(--neg); }}
    .badge.neutral {{ background: var(--elevated); color: var(--text-2); border: 1px solid var(--border); }}
    .badge.accent {{ background: color-mix(in srgb, var(--accent) 12%, transparent); color: var(--accent); }}

    /* Detail */
    .meta-grid {{
      display: grid; grid-template-columns: repeat(auto-fit, minmax(175px, 1fr)); gap: 12px;
      padding: 15px 18px; background: var(--elevated); border-bottom: 1px solid var(--border-soft);
    }}
    .meta-item label {{ display: block; font-size: 11px; font-weight: 600; color: var(--text-3); margin-bottom: 3px; }}
    .meta-item div {{ font-size: 13px; font-weight: 600; color: var(--text); }}
    .meta-item .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12.5px; }}

    table {{ width: 100%; border-collapse: collapse; font-size: 12.5px; }}
    th {{
      text-align: left; padding: 10px 16px; font-size: 11px; font-weight: 700; text-transform: uppercase;
      letter-spacing: 0.4px; color: var(--text-3); background: #fafbfc; border-bottom: 1px solid var(--border);
    }}
    td {{ padding: 12px 16px; border-bottom: 1px solid var(--border-soft); vertical-align: middle; }}
    tr:last-child td {{ border-bottom: none; }}
    tr:hover td {{ background: #fafbfd; }}
    .num {{ text-align: right; font-variant-numeric: tabular-nums; font-weight: 700; white-space: nowrap; }}
    .num.pos {{ color: var(--pos); }}
    .num.neg {{ color: var(--text); }}
    .item-sub {{ font-size: 11px; color: var(--text-3); margin-top: 2px; }}
    .empty {{ padding: 40px 20px; text-align: center; color: var(--text-3); font-size: 13px; }}

    /* API Tab */
    .api-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }}
    .api-card {{ background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); padding: 18px 20px; }}
    .api-card h3 {{ font-size: 14px; font-weight: 700; margin: 0 0 8px; }}
    .api-card p {{ font-size: 12.5px; color: var(--text-2); margin: 0 0 12px; line-height: 1.5; }}
    .step-list {{ margin: 0 0 14px; padding-left: 18px; font-size: 12.5px; color: var(--text-2); line-height: 1.65; }}
    .cred-row {{
      display: flex; align-items: center; justify-content: space-between; gap: 10px;
      padding: 10px 12px; border: 1px solid var(--border-soft); border-radius: 8px; background: var(--elevated); margin-bottom: 8px;
    }}
    .cred-row strong {{ font-size: 12px; display: block; }}
    .cred-val {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px; color: var(--text-2); margin-top: 2px; word-break: break-all; }}
    pre.raw-box {{
      background: #0f172a; color: #e2e8f0; padding: 14px; border-radius: 8px; font-size: 12px;
      overflow-x: auto; max-height: 380px; margin: 12px 0 0; line-height: 1.55;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    }}

    /* Modal */
    .modal-backdrop {{
      position: fixed; inset: 0; background: rgba(15,23,42,0.45); display: none;
      align-items: center; justify-content: center; padding: 16px; z-index: 50;
    }}
    .modal-backdrop.open {{ display: flex; }}
    .modal {{
      width: 100%; max-width: 460px; background: var(--surface); border-radius: 12px;
      border: 1px solid var(--border); box-shadow: 0 20px 40px rgba(15,23,42,0.18); overflow: hidden;
    }}
    .modal-head {{ padding: 15px 18px; border-bottom: 1px solid var(--border-soft); display: flex; align-items: center; justify-content: space-between; }}
    .modal-head h3 {{ margin: 0; font-size: 15px; font-weight: 700; }}
    .modal-close {{ background: transparent; border: none; font-size: 20px; line-height: 1; color: var(--text-3); cursor: pointer; }}
    .modal-body {{ padding: 16px 18px; display: flex; flex-direction: column; gap: 12px; }}
    .field label {{ display: block; font-size: 12px; font-weight: 600; color: var(--text-2); margin-bottom: 5px; }}
    .field input, .field select {{
      width: 100%; padding: 8.5px 11px; border: 1px solid var(--border); border-radius: 8px;
      font-size: 13px; color: var(--text); background: #fff; outline: none;
    }}
    .field input:focus, .field select:focus {{ border-color: var(--accent); }}
    .modal-err {{ display: none; font-size: 12px; color: var(--neg); background: var(--neg-bg); border: 1px solid #fecaca; padding: 8px 10px; border-radius: 7px; }}
    .modal-foot {{ padding: 12px 18px; border-top: 1px solid var(--border-soft); display: flex; justify-content: flex-end; gap: 8px; background: var(--elevated); }}

    /* Toast */
    .toast {{
      position: fixed; right: 20px; bottom: 20px; background: #0f172a; color: #fff;
      padding: 11px 16px; border-radius: 9px; font-size: 12.5px; font-weight: 600;
      box-shadow: 0 10px 25px rgba(15,23,42,0.25); opacity: 0; transform: translateY(8px);
      pointer-events: none; transition: all 0.2s ease; z-index: 80; max-width: 380px;
    }}
    .toast.show {{ opacity: 1; transform: translateY(0); }}
    .toast.err {{ background: #b91c1c; }}

    @media (max-width: 1024px) {{
      .kpi-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
      .workspace, .api-grid {{ grid-template-columns: 1fr; }}
    }}
    @media (max-width: 760px) {{
      .layout {{ flex-direction: column; }}
      .sidebar {{ width: 100%; border-right: none; border-bottom: 1px solid var(--border); }}
      .search-box input {{ width: 100%; }}
    }}
  </style>
</head>
<body>
  <div class="layout">
    <aside class="sidebar">
      <div>
        <div class="brand-box">
          <div class="brand-mark">{brand_short}</div>
          <div style="min-width:0">
            <div class="brand-title">{brand_name}</div>
            <div class="brand-sub"><span>{brand_sub}</span> <span class="env-pill">Admin</span></div>
          </div>
        </div>

        <div class="nav-section">Quản trị</div>
        <button type="button" class="nav-btn active" id="navOps" onclick="switchTab('ops')">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/></svg>
          <span>Quản lý vận hành</span>
        </button>
        <button type="button" class="nav-btn" id="navApi" onclick="switchTab('api')">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/></svg>
          <span>Đối tác &amp; API</span>
        </button>
      </div>

      <div class="switcher">
        <div class="nav-section">Chuyển hệ thống đối tác</div>
        {switcher_block}
      </div>
    </aside>

    <main class="main">
      <header class="topbar">
        <div class="topbar-left">
          <h1 id="pageTitle">Quản lý {entity_label} &amp; {item_label}</h1>
          <p id="pageSub">Theo dõi, cập nhật trạng thái thanh toán và đồng bộ trực tiếp sang FINPULSE.</p>
        </div>
        <div class="topbar-actions" id="opsToolbar">
          <div class="search-box">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>
            <input id="searchInput" type="text" placeholder="Tìm theo mã hoặc tên..." oninput="renderList()" />
          </div>
          <button type="button" class="btn" onclick="loadOverview(true)">Làm mới</button>
          <button type="button" class="btn primary" onclick="openEntityModal()">+ {add_entity_title}</button>
        </div>
      </header>

      <div class="content">
        <!-- TAB 1: OPERATIONS -->
        <section id="tabOps">
          <div class="kpi-grid" id="kpiGrid"></div>
          <div class="workspace">
            <div class="panel">
              <div class="panel-head">
                <div>
                  <h2 id="listTitle">Danh sách {entity_label}</h2>
                  <small id="listCount">0 bản ghi</small>
                </div>
              </div>
              <div class="entity-list" id="entityList"></div>
            </div>

            <div class="panel" id="detailPanel">
              <div class="empty">Chọn một {entity_label} ở danh sách bên trái để xem chi tiết.</div>
            </div>
          </div>
        </section>

        <!-- TAB 2: PARTNER & API -->
        <section id="tabApi" style="display:none;">
          <div class="api-grid">
            <div class="api-card">
              <h3>Giao thức tích hợp với FINPULSE</h3>
              <p><strong>{protocol_name}</strong></p>
              <ol class="step-list" id="protocolSteps"></ol>
              <div style="display:flex;gap:8px;flex-wrap:wrap;">
                <a class="btn primary sm" href="/docs" target="_blank">Mở Swagger /docs ↗</a>
                <a class="btn sm" href="/health" target="_blank">Kiểm tra /health</a>
              </div>
            </div>

            <div class="api-card">
              <h3>Thông tin xác thực đối tác</h3>
              <p>Các khóa đang được cấp quyền gọi API từ FINPULSE Integration Service.</p>
              <div id="credList"></div>
            </div>
          </div>

          <div class="api-card" style="margin-top:16px;">
            <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;">
              <div>
                <h3 style="margin-bottom:4px;">Kiểm tra dữ liệu trả về thô ({raw_format})</h3>
                <p style="margin:0;">Xem đúng cấu trúc payload {raw_format} mà cổng đối tác trả ra cho một {entity_label}.</p>
              </div>
              <div style="display:flex;gap:8px;align-items:center;">
                <select id="rawEntitySelect" style="padding:7px 10px;border:1px solid var(--border);border-radius:8px;font-size:12.5px;" onchange="fetchRawPayload()"></select>
                <button type="button" class="btn sm" onclick="fetchRawPayload()">Tải {raw_format}</button>
              </div>
            </div>
            <pre class="raw-box" id="rawBox">Chọn một {entity_label} để xem dữ liệu {raw_format}...</pre>
          </div>
        </section>
      </div>
    </main>
  </div>

  <!-- Generic Form Modal -->
  <div class="modal-backdrop" id="formModal" onclick="if(event.target===this) closeModal()">
    <div class="modal">
      <div class="modal-head">
        <h3 id="modalTitle">Thêm mới</h3>
        <button type="button" class="modal-close" onclick="closeModal()">&times;</button>
      </div>
      <form id="modalForm" onsubmit="submitModal(event)">
        <div class="modal-body">
          <div class="modal-err" id="modalErr"></div>
          <div id="modalFields" style="display:flex;flex-direction:column;gap:12px;"></div>
        </div>
        <div class="modal-foot">
          <button type="button" class="btn sm" onclick="closeModal()">Hủy</button>
          <button type="submit" class="btn primary sm" id="modalSubmitBtn">Lưu</button>
        </div>
      </form>
    </div>
  </div>

  <div class="toast" id="toast"></div>

  <script>
    const CFG = {cfg_json};
    let STATE = {{ kpis: [], entities: [], credentials: [] }};
    let SELECTED_ID = null;
    let ACTIVE_TAB = 'ops';
    let MODAL_CTX = null; // {{ endpoint, fields }}
    let REVEALED_CREDS = {{}};

    function esc(s) {{
      return String(s ?? '').replace(/[&<>"']/g, (c) => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[c]));
    }}

    function fmtVnd(n) {{
      return Number(n || 0).toLocaleString('vi-VN') + ' ₫';
    }}

    function showToast(msg, isErr = false) {{
      const el = document.getElementById('toast');
      el.textContent = msg;
      el.className = 'toast show' + (isErr ? ' err' : '');
      clearTimeout(window.__toastTimer);
      window.__toastTimer = setTimeout(() => {{ el.className = 'toast'; }}, 3200);
    }}

    function switchTab(tab) {{
      ACTIVE_TAB = tab;
      document.getElementById('tabOps').style.display = tab === 'ops' ? 'block' : 'none';
      document.getElementById('tabApi').style.display = tab === 'api' ? 'block' : 'none';
      document.getElementById('opsToolbar').style.display = tab === 'ops' ? 'flex' : 'none';
      document.getElementById('navOps').classList.toggle('active', tab === 'ops');
      document.getElementById('navApi').classList.toggle('active', tab === 'api');
      document.getElementById('pageTitle').textContent =
        tab === 'ops'
          ? 'Quản lý ' + CFG.entityLabel + ' & ' + CFG.itemLabel
          : 'Đối tác & API kết nối';
      document.getElementById('pageSub').textContent =
        tab === 'ops'
          ? (CFG.mode === 'BANKING'
              ? 'Quản lý tài khoản, số dư và phát sinh giao dịch đồng bộ với FINPULSE.'
              : 'Theo dõi, gạch nợ và phát hành ' + CFG.itemLabel + ' để đồng bộ tức thì sang FINPULSE.')
          : 'Cấu hình xác thực, tài liệu Swagger và kiểm tra dữ liệu ' + CFG.rawFormat + ' thô.';
      if (tab === 'api') fetchRawPayload();
    }}

    async function loadOverview(silent = false) {{
      try {{
        const res = await fetch('/admin/api/overview');
        if (!res.ok) throw new Error('HTTP ' + res.status);
        STATE = await res.json();
        if (!SELECTED_ID || !STATE.entities.some((e) => e.id === SELECTED_ID)) {{
          SELECTED_ID = STATE.entities[0] ? STATE.entities[0].id : null;
        }}
        renderKpis();
        renderList();
        renderDetail();
        renderApiTab();
        if (silent) showToast('Đã làm mới dữ liệu');
      }} catch (err) {{
        showToast('Không thể tải dữ liệu: ' + err.message, true);
      }}
    }}

    function renderKpis() {{
      const grid = document.getElementById('kpiGrid');
      grid.innerHTML = (STATE.kpis || []).map((k) => `
        <div class="kpi-card">
          <span class="kpi-label">${{esc(k.label)}}</span>
          <span class="kpi-val ${{esc(k.tone || '')}}">${{esc(k.value)}}</span>
          <span class="kpi-sub">${{esc(k.sub || '')}}</span>
        </div>
      `).join('');
    }}

    function renderList() {{
      const q = (document.getElementById('searchInput').value || '').trim().toLowerCase();
      const filtered = (STATE.entities || []).filter((e) =>
        !q ||
        (e.code || '').toLowerCase().includes(q) ||
        (e.title || '').toLowerCase().includes(q) ||
        (e.subtitle || '').toLowerCase().includes(q)
      );
      document.getElementById('listCount').textContent = filtered.length + ' ' + CFG.entityLabel;
      const box = document.getElementById('entityList');
      if (!filtered.length) {{
        box.innerHTML = '<div class="empty">Không tìm thấy ' + esc(CFG.entityLabel) + ' phù hợp.</div>';
        return;
      }}
      box.innerHTML = filtered.map((e) => `
        <button type="button" class="entity-row ${{e.id === SELECTED_ID ? 'selected' : ''}}" onclick="selectEntity('${{esc(e.id)}}')">
          <div style="min-width:0">
            <div class="entity-title">${{esc(e.title)}}</div>
            <div class="entity-code">${{esc(e.code)}}</div>
            <div class="entity-sub">${{esc(e.subtitle)}}</div>
          </div>
          <span class="badge ${{esc(e.badge_tone || 'neutral')}}">${{esc(e.badge)}}</span>
        </button>
      `).join('');
    }}

    function selectEntity(id) {{
      SELECTED_ID = id;
      renderList();
      renderDetail();
    }}

    function renderDetail() {{
      const panel = document.getElementById('detailPanel');
      const ent = (STATE.entities || []).find((e) => e.id === SELECTED_ID);
      if (!ent) {{
        panel.innerHTML = '<div class="empty">Chưa có dữ liệu ' + esc(CFG.entityLabel) + '.</div>';
        return;
      }}

      const metaHtml = (ent.meta || []).map((m) => `
        <div class="meta-item">
          <label>${{esc(m.label)}}</label>
          <div class="${{m.mono ? 'mono' : ''}}">${{esc(m.value)}}</div>
        </div>
      `).join('');

      const items = ent.items || [];
      let tableHtml = '';
      if (!items.length) {{
        tableHtml = '<div class="empty">Chưa có ' + esc(CFG.itemLabel) + ' nào.</div>';
      }} else if (CFG.mode === 'BANKING') {{
        tableHtml = `
          <table>
            <thead>
              <tr>
                <th>Nội dung giao dịch</th>
                <th>Thời gian</th>
                <th>Loại</th>
                <th style="text-align:right">Số tiền</th>
              </tr>
            </thead>
            <tbody>
              ${{items.map((it) => `
                <tr>
                  <td>
                    <strong>${{esc(it.title)}}</strong>
                    <div class="item-sub">Mã: ${{esc(it.id)}}</div>
                  </td>
                  <td style="white-space:nowrap;color:var(--text-2)">${{esc(it.date_text)}}</td>
                  <td><span class="badge ${{it.status === 'INCOME' ? 'positive' : 'neutral'}}">${{esc(it.status_label)}}</span></td>
                  <td class="num ${{it.status === 'INCOME' ? 'pos' : 'neg'}}">${{it.amount_sign}}${{fmtVnd(it.amount)}}</td>
                </tr>
              `).join('')}}
            </tbody>
          </table>`;
      }} else {{
        tableHtml = `
          <table>
            <thead>
              <tr>
                <th>Kỳ &amp; chi tiết</th>
                <th>Trạng thái</th>
                <th style="text-align:right">Số tiền</th>
                <th style="text-align:right">Thao tác</th>
              </tr>
            </thead>
            <tbody>
              ${{items.map((it) => {{
                const isPaid = it.status === 'PAID';
                const nextStatus = isPaid ? 'UNPAID' : 'PAID';
                return `
                  <tr>
                    <td>
                      <strong>${{esc(it.title)}}</strong>
                      <div class="item-sub">${{esc(it.extra)}} · Mã: ${{esc(it.id)}}</div>
                    </td>
                    <td><span class="badge ${{isPaid ? 'positive' : 'warning'}}">${{esc(it.status_label)}}</span></td>
                    <td class="num">${{fmtVnd(it.amount)}}</td>
                    <td style="text-align:right;white-space:nowrap">
                      <button type="button" class="btn sm ${{isPaid ? 'ghost-warn' : 'pos'}}" onclick="toggleBillStatus('${{esc(ent.id)}}', '${{esc(it.id)}}', '${{nextStatus}}')">
                        ${{isPaid ? 'Đặt chưa thu' : 'Gạch nợ (Đã thu)'}}
                      </button>
                    </td>
                  </tr>`;
              }}).join('')}}
            </tbody>
          </table>`;
      }}

      panel.innerHTML = `
        <div class="panel-head">
          <div>
            <h2>${{esc(ent.title)}} <span style="font-weight:500;color:var(--text-3);font-family:monospace;font-size:12px;">(${{esc(ent.code)}})</span></h2>
            <small>${{items.length}} ${{esc(CFG.itemLabel)}} gần nhất</small>
          </div>
          <button type="button" class="btn primary sm" onclick="openItemModal()">+ ${{esc(CFG.addItemTitle)}}</button>
        </div>
        <div class="meta-grid">${{metaHtml}}</div>
        <div style="overflow-x:auto">${{tableHtml}}</div>
      `;
    }}

    async function toggleBillStatus(entityId, itemId, targetStatus) {{
      if (!CFG.toggleItemEndpointTpl) return;
      const url = CFG.toggleItemEndpointTpl
        .replace('{{id}}', encodeURIComponent(entityId))
        .replace('{{item_id}}', encodeURIComponent(itemId));
      try {{
        const res = await fetch(url, {{
          method: 'PATCH',
          headers: {{ 'Content-Type': 'application/json' }},
          body: JSON.stringify({{ status: targetStatus }}),
        }});
        if (!res.ok) {{
          const err = await res.json().catch(() => ({{}}));
          throw new Error(err.detail || ('HTTP ' + res.status));
        }}
        showToast(targetStatus === 'PAID' ? 'Đã gạch nợ hóa đơn — sẵn sàng đồng bộ sang FINPULSE' : 'Đã chuyển hóa đơn về Chưa thanh toán');
        await loadOverview(false);
      }} catch (err) {{
        showToast('Cập nhật thất bại: ' + err.message, true);
      }}
    }}

    function renderApiTab() {{
      const stepsEl = document.getElementById('protocolSteps');
      stepsEl.innerHTML = (CFG.protocolSteps || []).map((s) => '<li>' + esc(s) + '</li>').join('');

      const credEl = document.getElementById('credList');
      credEl.innerHTML = (STATE.credentials || []).map((c, idx) => {{
        const revealed = Boolean(REVEALED_CREDS[idx]);
        const shown = c.is_secret && !revealed ? '••••••••••••••••' : c.value;
        return `
          <div class="cred-row">
            <div style="min-width:0">
              <strong>${{esc(c.label)}}</strong>
              <div class="cred-val">${{esc(shown)}}</div>
            </div>
            <div style="display:flex;gap:6px;flex-shrink:0">
              ${{c.is_secret ? `<button type="button" class="btn sm" onclick="toggleReveal(${{idx}})">${{revealed ? 'Ẩn' : 'Hiện'}}</button>` : ''}}
              <button type="button" class="btn sm" onclick="copyText('${{esc(c.value)}}')">Copy</button>
            </div>
          </div>`;
      }}).join('');

      const sel = document.getElementById('rawEntitySelect');
      const curVal = sel.value || SELECTED_ID || '';
      sel.innerHTML = (STATE.entities || []).map((e) =>
        `<option value="${{esc(e.code)}}" ${{e.code === curVal ? 'selected' : ''}}>${{esc(e.code)}} — ${{esc(e.title)}}</option>`
      ).join('');
    }}

    function toggleReveal(idx) {{
      REVEALED_CREDS[idx] = !REVEALED_CREDS[idx];
      renderApiTab();
    }}

    function copyText(text) {{
      navigator.clipboard?.writeText(text);
      showToast('Đã sao chép vào clipboard');
    }}

    async function fetchRawPayload() {{
      const code = document.getElementById('rawEntitySelect').value;
      const box = document.getElementById('rawBox');
      if (!code) {{ box.textContent = 'Không có bản ghi nào.'; return; }}
      box.textContent = 'Đang tải...';
      try {{
        const url = CFG.lookupUrlTpl.replace('{{code}}', encodeURIComponent(code));
        const res = await fetch(url);
        const ctype = res.headers.get('content-type') || '';
        const text = await res.text();
        if (ctype.includes('json')) {{
          box.textContent = JSON.stringify(JSON.parse(text), null, 2);
        }} else {{
          box.textContent = text;
        }}
      }} catch (err) {{
        box.textContent = 'Lỗi tải dữ liệu: ' + err.message;
      }}
    }}

    function openFormModal(title, endpoint, fields) {{
      MODAL_CTX = {{ endpoint, fields }};
      document.getElementById('modalTitle').textContent = title;
      const errEl = document.getElementById('modalErr');
      errEl.style.display = 'none';
      errEl.textContent = '';

      document.getElementById('modalFields').innerHTML = fields.map((f) => {{
        if (f.type === 'select') {{
          const opts = (f.options || []).map((o) =>
            `<option value="${{esc(o.value)}}" ${{o.value === f.default ? 'selected' : ''}}>${{esc(o.label)}}</option>`
          ).join('');
          return `<div class="field"><label>${{esc(f.label)}}</label><select name="${{esc(f.name)}}" ${{f.required ? 'required' : ''}}>${{opts}}</select></div>`;
        }}
        return `
          <div class="field">
            <label>${{esc(f.label)}}${{f.required ? ' *' : ''}}</label>
            <input name="${{esc(f.name)}}" type="${{esc(f.type || 'text')}}" value="${{esc(f.default ?? '')}}" placeholder="${{esc(f.placeholder || '')}}" ${{f.required ? 'required' : ''}} />
          </div>`;
      }}).join('');

      document.getElementById('formModal').classList.add('open');
    }}

    function openEntityModal() {{
      openFormModal(CFG.addEntityTitle, CFG.addEntityEndpoint, CFG.addEntityFields);
    }}

    function openItemModal() {{
      if (!SELECTED_ID) return;
      const ep = CFG.addItemEndpointTpl.replace('{{id}}', encodeURIComponent(SELECTED_ID));
      openFormModal(CFG.addItemTitle, ep, CFG.addItemFields);
    }}

    function closeModal() {{
      document.getElementById('formModal').classList.remove('open');
      MODAL_CTX = null;
    }}

    async function submitModal(e) {{
      e.preventDefault();
      if (!MODAL_CTX) return;
      const btn = document.getElementById('modalSubmitBtn');
      const errEl = document.getElementById('modalErr');
      errEl.style.display = 'none';
      btn.disabled = true;

      const fd = new FormData(e.target);
      const body = {{}};
      for (const f of MODAL_CTX.fields) {{
        const raw = fd.get(f.name);
        body[f.name] = f.type === 'number' ? Number(raw || 0) : String(raw || '').trim();
      }}

      try {{
        const res = await fetch(MODAL_CTX.endpoint, {{
          method: 'POST',
          headers: {{ 'Content-Type': 'application/json' }},
          body: JSON.stringify(body),
        }});
        const data = await res.json().catch(() => ({{}}));
        if (!res.ok) throw new Error(data.detail || ('HTTP ' + res.status));
        if (data.selected_id) SELECTED_ID = data.selected_id;
        closeModal();
        showToast(data.message || 'Đã lưu thay đổi thành công');
        await loadOverview(false);
      }} catch (err) {{
        errEl.textContent = err.message;
        errEl.style.display = 'block';
      }} finally {{
        btn.disabled = false;
      }}
    }}

    loadOverview(false);
  </script>
</body>
</html>"""

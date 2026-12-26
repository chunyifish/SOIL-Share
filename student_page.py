"""
Generates the standalone student download web page (index.html) and manifest.json
uploaded to Cloudflare R2 for each classroom sharing session.
"""

from __future__ import annotations

import hashlib
import html
import json
from typing import Any


def compute_pin_token(session_id: str, pin: str) -> str:
    """Derive a deterministic 16-char subpath token from session_id + PIN."""
    raw = f"classdrop:{session_id}:{pin.strip()}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:16]


def build_manifest(
    title: str,
    created_at: str,
    files: list[dict[str, Any]],
    zip_info: dict[str, Any] | None = None,
) -> bytes:
    payload = {
        "title": title,
        "created_at": created_at,
        "files": files,
        "zip": zip_info,
    }
    return json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")


def build_student_index_html(
    session_id: str,
    title: str,
    created_at: str,
    requires_pin: bool,
    manifest_rel_path: str = "manifest.json",
) -> bytes:
    """Build an ultra-minimalist, fast, PC-friendly student download page."""
    safe_title = html.escape(title or "課堂教材下載")
    safe_created = html.escape(created_at)
    js_session_id = json.dumps(session_id)
    js_requires_pin = "true" if requires_pin else "false"
    js_manifest_path = json.dumps(manifest_rel_path)

    page = f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{safe_title} — SOIL Share</title>
  <link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 -90 740 740'%3E%3Cg transform='translate(-6 -2)'%3E%3Cpath d='M170 111C76 154 22 238 22 328C22 454 124 550 232 550C298 550 335 504 335 448C335 390 294 360 236 340C172 318 122 274 122 210C122 164 144 132 170 111ZM268.5 449A26.5 26.5 0 1 0 215.5 449A26.5 26.5 0 1 0 268.5 449Z' fill='%230E6135' fill-rule='evenodd'/%3E%3Cpath d='M335 535C424 504 481 416 481 322C481 264 458 206 423 170C418 158 417 148 420 140C464 128 487 86 477 14C414 26 374 62 382 112C384 120 388 127 392 131C398 100 418 72 443 55C418 82 405 114 406 150C407 178 417 204 430 222C408 198 394 170 391 143C362 116 316 98 268 98C206 98 169 144 169 198C169 258 214 288 274 310C338 334 382 376 381 436C380 478 358 514 335 535ZM288.5 197A26.5 26.5 0 1 0 235.5 197A26.5 26.5 0 1 0 288.5 197Z' fill='%237CB33B' fill-rule='evenodd'/%3E%3Cpath d='M604 176Q613 166 622 176L716 280Q726 291 711 291H655V352Q655 364 643 364H583Q571 364 571 352V291H515Q500 291 510 280Z' fill='%230E6135'/%3E%3Crect x='503' y='394' width='220' height='58' rx='14' fill='%237CB33B'/%3E%3C/g%3E%3C/svg%3E" />
  <style>
    :root {{
      --bg: #f6f8f7;
      --surface: #ffffff;
      --text: #1c2420;
      --text-strong: #111815;
      --muted: #606c66;
      --faint: #8c9690;
      --line: #e2e6e2;
      --primary: #0E6135;
      --primary-hover: #0a4d2a;
      --primary-soft: rgba(14, 97, 53, 0.08);
      --soil-brown: #4A3F35;
      --danger: #a63d2e;
      --mono: "JetBrains Mono", "Cascadia Mono", Consolas, "Courier New", monospace;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: "Noto Sans TC", "Segoe UI", "Microsoft JhengHei", system-ui, -apple-system, sans-serif;
      background: var(--bg);
      color: var(--text);
      min-height: 100vh;
      display: flex;
      justify-content: center;
      padding: 56px 24px 40px;
      -webkit-font-smoothing: antialiased;
    }}
    .wrap {{
      width: 100%;
      max-width: 720px;
      display: flex;
      flex-direction: column;
    }}
    .header {{
      display: flex;
      align-items: center;
      gap: 16px;
      margin-bottom: 32px;
    }}
    .logo {{
      width: 44px;
      height: 44px;
      border-radius: 10px;
      background: var(--surface);
      border: 1px solid var(--line);
      display: grid;
      place-items: center;
      padding: 6px;
      flex: none;
    }}
    .logo svg {{ width: 100%; height: 100%; display: block; }}
    .brand-tag {{
      font-size: 11px;
      font-weight: 600;
      letter-spacing: 0.06em;
      color: var(--primary);
      margin-bottom: 3px;
    }}
    .brand-tag span {{ color: var(--soil-brown); font-weight: 400; }}
    h1 {{
      margin: 0;
      font-size: 22px;
      font-weight: 600;
      color: var(--text-strong);
      line-height: 1.3;
    }}
    .meta {{
      color: var(--faint);
      font-size: 12px;
      margin-top: 4px;
    }}
    .panel {{
      background: var(--surface);
      border: 1px solid var(--line);
      border-radius: 12px;
      padding: 8px 24px 12px;
    }}
    .pin-box {{
      padding: 44px 16px;
      text-align: center;
    }}
    .pin-box h2 {{
      margin: 0 0 8px;
      font-size: 18px;
      font-weight: 600;
      color: var(--text-strong);
    }}
    .pin-box p {{
      margin: 0 0 28px;
      color: var(--muted);
      font-size: 13px;
    }}
    .pin-form {{
      display: flex;
      justify-content: center;
      gap: 12px;
      max-width: 300px;
      margin: 0 auto;
    }}
    .pin-input {{
      flex: 1;
      font-family: var(--mono);
      font-size: 20px;
      letter-spacing: 0.25em;
      text-align: center;
      padding: 8px 0;
      border: none;
      border-bottom: 1px solid #cdd3ce;
      border-radius: 0;
      background: transparent;
      color: var(--text-strong);
      outline: none;
    }}
    .pin-input:focus {{ border-bottom-color: var(--primary); }}
    .btn {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 6px;
      border: 1px solid transparent;
      border-radius: 8px;
      padding: 9px 16px;
      font-size: 13px;
      font-weight: 500;
      cursor: pointer;
      text-decoration: none;
      transition: background 0.14s ease, border-color 0.14s ease;
      font-family: inherit;
      white-space: nowrap;
    }}
    .btn svg {{
      width: 15px;
      height: 15px;
      stroke: currentColor;
      fill: none;
      stroke-width: 1.7;
      stroke-linecap: round;
      stroke-linejoin: round;
      flex: none;
    }}
    .btn-primary {{ background: var(--primary); color: #fff; }}
    .btn-primary:hover {{ background: var(--primary-hover); }}
    .btn-outline {{
      background: var(--bg);
      color: var(--text);
      border-color: var(--line);
      padding: 6px 12px;
      font-size: 12px;
    }}
    .btn-outline:hover {{ background: var(--primary-soft); border-color: rgba(14, 97, 53, 0.25); color: var(--primary); }}
    .error-msg {{
      color: var(--danger);
      font-size: 12px;
      margin-top: 14px;
      min-height: 16px;
    }}
    .toolbar {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
      padding: 18px 0 16px;
      border-bottom: 1px solid var(--line);
      flex-wrap: wrap;
    }}
    .summary {{
      font-size: 13px;
      color: var(--muted);
    }}
    .summary strong {{ color: var(--text-strong); font-weight: 600; }}
    .file-list {{
      list-style: none;
      margin: 0;
      padding: 0;
    }}
    .file-item {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
      padding: 15px 0;
      border-bottom: 1px solid var(--line);
    }}
    .file-item:last-child {{ border-bottom: none; }}
    .file-info {{
      min-width: 0;
      flex: 1;
    }}
    .file-name {{
      font-size: 14px;
      font-weight: 500;
      color: var(--text-strong);
      word-break: break-all;
    }}
    .file-size {{
      font-family: var(--mono);
      color: var(--faint);
      font-size: 12px;
      margin-top: 2px;
    }}
    .footer {{
      text-align: center;
      color: var(--faint);
      font-size: 11px;
      margin-top: 28px;
      letter-spacing: 0.02em;
    }}
    .hidden {{ display: none !important; }}
    .loading {{
      padding: 40px 0;
      text-align: center;
      color: var(--faint);
      font-size: 13px;
    }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="header">
      <div class="logo" aria-hidden="true">
        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 -90 740 740">
          <g transform="translate(-6 -2)">
            <path d="M 170 111 C 76 154, 22 238, 22 328 C 22 454, 124 550, 232 550 C 298 550, 335 504, 335 448 C 335 390, 294 360, 236 340 C 172 318, 122 274, 122 210 C 122 164, 144 132, 170 111 Z M 268.5 449.0 A 26.5 26.5 0 1 0 215.5 449.0 A 26.5 26.5 0 1 0 268.5 449.0 Z" fill="#0E6135" fill-rule="evenodd"/>
            <path d="M 335 535 C 424 504, 481 416, 481 322 C 481 264, 458 206, 423 170 C 418 158, 417 148, 420 140 C 464 128, 487 86, 477 14 C 414 26, 374 62, 382 112 C 384 120, 388 127, 392 131 C 398 100, 418 72, 443 55 C 418 82, 405 114, 406 150 C 407 178, 417 204, 430 222 C 408 198, 394 170, 391 143 C 362 116, 316 98, 268 98 C 206 98, 169 144, 169 198 C 169 258, 214 288, 274 310 C 338 334, 382 376, 381 436 C 380 478, 358 514, 335 535 Z M 288.5 197.0 A 26.5 26.5 0 1 0 235.5 197.0 A 26.5 26.5 0 1 0 288.5 197.0 Z" fill="#7CB33B" fill-rule="evenodd"/>
            <path d="M 604 176 Q 613 166 622 176 L 716 280 Q 726 291 711 291 H 655 V 352 Q 655 364 643 364 H 583 Q 571 364 571 352 V 291 H 515 Q 500 291 510 280 Z" fill="#0E6135"/>
            <rect x="503" y="394" width="220" height="58" rx="14" fill="#7CB33B"/>
          </g>
        </svg>
      </div>
      <div>
        <div class="brand-tag">SOIL <span>Share</span></div>
        <h1 id="pageTitle">{safe_title}</h1>
        <div class="meta">建立於 {safe_created}</div>
      </div>
    </div>

    <div class="panel">
      <div id="pinSection" class="pin-box hidden">
        <h2>輸入課堂取件碼</h2>
        <p>此分享已啟用取件碼保護</p>
        <form id="pinForm" class="pin-form">
          <input id="pinInput" class="pin-input" type="text" inputmode="numeric" maxlength="8" placeholder="••••" autocomplete="off" required />
          <button type="submit" class="btn btn-primary">解鎖</button>
        </form>
        <div id="pinError" class="error-msg"></div>
      </div>

      <div id="loadingSection" class="loading">正在載入教材清單...</div>

      <div id="contentSection" class="hidden">
        <div class="toolbar">
          <div class="summary" id="summaryText"></div>
          <a id="zipBtn" class="btn btn-primary hidden" download>
            <svg viewBox="0 0 24 24"><path d="M12 5v14M6 13l6 6 6-6"></path></svg>
            <span id="zipBtnLabel">全部打包下載</span>
          </a>
        </div>
        <ul id="fileList" class="file-list"></ul>
      </div>
    </div>

    <div class="footer">SOIL Share · 下課停止分享後連結將自動失效</div>
  </div>

  <script>
    const SESSION_ID = {js_session_id};
    const REQUIRES_PIN = {js_requires_pin};
    const DEFAULT_MANIFEST = {js_manifest_path};

    function formatSize(bytes) {{
      if (bytes === 0) return '0 B';
      const units = ['B', 'KB', 'MB', 'GB'];
      const i = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
      return (bytes / Math.pow(1024, i)).toFixed(i === 0 ? 0 : 1) + ' ' + units[i];
    }}

    async function sha256Hex(str) {{
      const buf = new TextEncoder().encode(str);
      const digest = await crypto.subtle.digest('SHA-256', buf);
      return Array.from(new Uint8Array(digest)).map(b => b.toString(16).padStart(2, '0')).join('');
    }}

    function renderManifest(manifest, basePrefix) {{
      document.getElementById('loadingSection').classList.add('hidden');
      document.getElementById('pinSection').classList.add('hidden');
      document.getElementById('contentSection').classList.remove('hidden');

      if (manifest.title) {{
        document.getElementById('pageTitle').textContent = manifest.title;
      }}

      const files = manifest.files || [];
      const totalBytes = files.reduce((acc, f) => acc + (f.size || 0), 0);
      document.getElementById('summaryText').innerHTML =
        `共 <strong>${{files.length}}</strong> 個檔案 · <strong>${{formatSize(totalBytes)}}</strong>`;

      const zipBtn = document.getElementById('zipBtn');
      const zipLabel = document.getElementById('zipBtnLabel');
      if (manifest.zip && manifest.zip.path) {{
        zipBtn.href = basePrefix + manifest.zip.path;
        zipBtn.download = manifest.zip.name || 'class-materials.zip';
        zipLabel.textContent = `全部下載 (${{formatSize(manifest.zip.size || 0)}})`;
        zipBtn.classList.remove('hidden');
      }} else {{
        zipBtn.classList.add('hidden');
      }}

      const list = document.getElementById('fileList');
      list.innerHTML = '';
      files.forEach(file => {{
        const li = document.createElement('li');
        li.className = 'file-item';

        const info = document.createElement('div');
        info.className = 'file-info';
        const nameEl = document.createElement('div');
        nameEl.className = 'file-name';
        nameEl.textContent = file.display_name || file.name;
        const sizeEl = document.createElement('div');
        sizeEl.className = 'file-size';
        sizeEl.textContent = formatSize(file.size || 0);
        info.appendChild(nameEl);
        info.appendChild(sizeEl);

        const a = document.createElement('a');
        a.className = 'btn btn-outline';
        a.href = basePrefix + file.path;
        a.download = file.name;
        a.textContent = '下載';

        li.appendChild(info);
        li.appendChild(a);
        list.appendChild(li);
      }});
    }}

    async function loadManifest(path, basePrefix) {{
      const resp = await fetch(path + '?t=' + Date.now(), {{ cache: 'no-store' }});
      if (!resp.ok) throw new Error('HTTP ' + resp.status);
      const data = await resp.json();
      renderManifest(data, basePrefix);
    }}

    document.getElementById('pinForm').addEventListener('submit', async (e) => {{
      e.preventDefault();
      const pin = document.getElementById('pinInput').value.trim();
      const errEl = document.getElementById('pinError');
      errEl.textContent = '';
      if (!pin) return;
      try {{
        const hash = await sha256Hex('classdrop:' + SESSION_ID + ':' + pin);
        const token = hash.slice(0, 16);
        await loadManifest(token + '/manifest.json', token + '/');
      }} catch (err) {{
        errEl.textContent = '取件碼錯誤，或此分享已結束。';
      }}
    }});

    (async function init() {{
      if (REQUIRES_PIN) {{
        document.getElementById('loadingSection').classList.add('hidden');
        document.getElementById('pinSection').classList.remove('hidden');
        document.getElementById('pinInput').focus();
      }} else {{
        try {{
          await loadManifest(DEFAULT_MANIFEST, '');
        }} catch (err) {{
          document.getElementById('loadingSection').textContent = '找不到教材清單，老師可能已結束此次分享。';
        }}
      }}
    }})();
  </script>
</body>
</html>
"""
    return page.encode("utf-8")

"""
SOIL Share — Pure Cloudflare R2 Classroom File Sharing Desktop App.
Zero external dependencies (Python 3 standard library only).
"""

from __future__ import annotations

import argparse
import datetime
import http.server
import json
import os
import re
import secrets
import shutil
import socket
import string
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import webbrowser
import zipfile
from pathlib import Path
from typing import Any, Optional

from qr_code import QRError, render_qr_svg
from r2_client import R2Client, R2Error
from setup_code import SetupCodeError, decode_setup_code, encode_setup_code
from student_page import build_manifest, build_student_index_html, compute_pin_token

FROZEN = bool(getattr(sys, "frozen", False))
BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
APP_DIR = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent
UI_DIR = BUNDLE_DIR / "ui"


def _migrate_legacy_data(legacy_dir: Path, new_dir: Path) -> None:
    """Copy config.json / sessions.json once from legacy ClassDropR2 dir if missing."""
    if not legacy_dir.exists():
        return
    for fname in ("config.json", "sessions.json"):
        src = legacy_dir / fname
        dst = new_dir / fname
        if src.exists() and not dst.exists():
            try:
                shutil.copy2(src, dst)
            except OSError:
                pass


def _get_data_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA")
    if base:
        try:
            d = Path(base) / "SOILShare"
            d.mkdir(parents=True, exist_ok=True)
            _migrate_legacy_data(Path(base) / "ClassDropR2", d)
            return d
        except OSError:
            pass
    d = APP_DIR / ".data"
    d.mkdir(parents=True, exist_ok=True)
    return d


DATA_DIR = _get_data_dir()
CONFIG_PATH = DATA_DIR / "config.json"
SESSIONS_PATH = DATA_DIR / "sessions.json"
DROP_TEMP_DIR = Path(tempfile.mkdtemp(prefix="soil_share_"))

DEFAULT_CONFIG: dict[str, Any] = {
    "account_id": "",
    "access_key_id": "",
    "secret_access_key": "",
    "bucket": "",
    "public_base_url": "",
    "default_title": "課堂教材下載",
    "auto_shorten": True,
}


def load_config() -> dict[str, Any]:
    cfg = dict(DEFAULT_CONFIG)
    if CONFIG_PATH.exists():
        try:
            saved = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(saved, dict):
                cfg.update(saved)
        except Exception:
            pass
    return cfg


def save_config(cfg: dict[str, Any]) -> None:
    CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def load_tracked_sessions() -> list[dict[str, str]]:
    if SESSIONS_PATH.exists():
        try:
            data = json.loads(SESSIONS_PATH.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return data
        except Exception:
            pass
    return []


def save_tracked_sessions(sessions: list[dict[str, str]]) -> None:
    SESSIONS_PATH.write_text(json.dumps(sessions, ensure_ascii=False, indent=2), encoding="utf-8")


def _random_id(length: int = 6) -> str:
    alphabet = "abcdefghjkmnpqrstuvwxyz23456789"
    return "".join(secrets.choice(alphabet) for _ in range(length))


_SHORT_URL_PROVIDERS: list[tuple[str, str, re.Pattern[str], float]] = [
    (
        "is.gd",
        "https://is.gd/create.php?format=simple&url=",
        re.compile(r"^https://is\.gd/[A-Za-z0-9_-]{3,32}$"),
        4.0,
    ),
    (
        "tinyurl",
        "https://tinyurl.com/api-create.php?url=",
        re.compile(r"^https://tinyurl\.com/[A-Za-z0-9_-]{3,32}$"),
        5.0,
    ),
]


def _is_r2_raw_host(url_or_base: str) -> bool:
    host = urllib.parse.urlparse(url_or_base).netloc.lower()
    return host.endswith(".r2.dev") or host.endswith(".r2.cloudflarestorage.com")


def _build_public_share_url(client: R2Client, session_id: str, index_key: str) -> tuple[str, bool]:
    """Return (share_url, is_direct_short). Uses /<id> when backed by SOIL Share Worker."""
    base = client.public_base_url.rstrip("/")
    if _is_r2_raw_host(base):
        return client.public_url_for(index_key), False
    return f"{base}/{session_id}", True


def _build_latest_pointer_bytes(session_id: str, updated_at: str) -> bytes:
    """Payload written to s/latest.json so Worker root URL redirects to active session."""
    return json.dumps(
        {"session_id": session_id, "updated_at": updated_at},
        ensure_ascii=False,
    ).encode("utf-8")


def _shorten_url(long_url: str, opener: Any = None) -> str:
    """Shorten a URL using is.gd (no interstitial preview) with TinyURL fallback."""
    parsed = urllib.parse.urlparse(long_url)
    if parsed.scheme not in ("https", "http") or not parsed.netloc:
        return ""

    fetch = opener or urllib.request.urlopen
    encoded = urllib.parse.quote(long_url, safe="")

    for _name, prefix, pattern, timeout in _SHORT_URL_PROVIDERS:
        try:
            req = urllib.request.Request(
                prefix + encoded,
                headers={"User-Agent": "SOILShare/1.0", "Accept": "text/plain"},
            )
            with fetch(req, timeout=timeout) as resp:
                candidate = resp.read().decode("utf-8", errors="ignore").strip()
                if pattern.match(candidate) and len(candidate) < len(long_url):
                    return candidate
        except Exception:
            continue
    return ""


class AppState:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.dialog_lock = threading.Lock()
        self.config: dict[str, Any] = load_config()
        # Staged items: [{"id": str, "path": str, "name": str, "display_name": str, "size": int, "is_temp": bool}]
        self.staged: list[dict[str, Any]] = []
        self.cancel_flag = False
        self.share: dict[str, Any] = {
            "status": "idle",  # idle | packing | uploading | active | stopping | error
            "session_id": "",
            "prefix": "",
            "title": "",
            "pin": "",
            "mode": "",  # public_page | presigned
            "share_url": "",
            "short_url": "",
            "root_url": "",
            "is_direct_short": False,
            "message": "",
            "error": "",
            "uploaded_bytes": 0,
            "total_bytes": 0,
            "percent": 0.0,
            "speed_mbps": 0.0,
            "current_file": "",
            "started_at": "",
            "file_count": 0,
        }

    def get_r2_client(self, override_cfg: Optional[dict[str, Any]] = None) -> R2Client:
        cfg = override_cfg if override_cfg is not None else self.config
        missing = [
            label
            for key, label in [
                ("account_id", "Account ID"),
                ("access_key_id", "Access Key ID"),
                ("secret_access_key", "Secret Access Key"),
                ("bucket", "Bucket 名稱"),
            ]
            if not str(cfg.get(key, "")).strip()
        ]
        if missing:
            raise R2Error(f"請先在右上角「R2 設定」填寫：{', '.join(missing)}")
        return R2Client(
            account_id=str(cfg["account_id"]),
            access_key_id=str(cfg["access_key_id"]),
            secret_access_key=str(cfg["secret_access_key"]),
            bucket=str(cfg["bucket"]),
            public_base_url=str(cfg.get("public_base_url", "")),
        )

    def snapshot(self) -> dict[str, Any]:
        with self.lock:
            tracked = load_tracked_sessions()
            active_id = self.share.get("session_id", "")
            leftover = [s for s in tracked if s.get("session_id") != active_id]
            safe_cfg = dict(self.config)
            # Mask secret in status responses; full config is returned only via /api/config
            has_creds = all(
                str(self.config.get(k, "")).strip()
                for k in ("account_id", "access_key_id", "secret_access_key", "bucket")
            )
            return {
                "configured": has_creds,
                "has_public_url": bool(str(self.config.get("public_base_url", "")).strip()),
                "default_title": safe_cfg.get("default_title", "課堂教材下載"),
                "staged": list(self.staged),
                "share": dict(self.share),
                "leftover_sessions": leftover,
            }

    def add_local_paths(self, paths: list[str], base_folder: Optional[str] = None) -> list[dict[str, Any]]:
        added: list[dict[str, Any]] = []
        with self.lock:
            existing_paths = {item["path"] for item in self.staged}
            for raw in paths:
                p = Path(raw)
                if not p.exists():
                    continue
                if p.is_file():
                    resolved = str(p.resolve())
                    if resolved in existing_paths:
                        continue
                    rel = str(p.relative_to(base_folder)).replace("\\", "/") if base_folder else p.name
                    item = {
                        "id": _random_id(8),
                        "path": resolved,
                        "name": p.name,
                        "display_name": rel,
                        "size": p.stat().st_size,
                        "is_temp": False,
                    }
                    self.staged.append(item)
                    existing_paths.add(resolved)
                    added.append(item)
                elif p.is_dir():
                    folder_parent = str(p.parent.resolve())
                    for root, _, filenames in os.walk(p):
                        for fn in filenames:
                            fp = Path(root) / fn
                            resolved = str(fp.resolve())
                            if resolved in existing_paths:
                                continue
                            rel = str(fp.relative_to(folder_parent)).replace("\\", "/")
                            item = {
                                "id": _random_id(8),
                                "path": resolved,
                                "name": fn,
                                "display_name": rel,
                                "size": fp.stat().st_size,
                                "is_temp": False,
                            }
                            self.staged.append(item)
                            existing_paths.add(resolved)
                            added.append(item)
        return added

    def add_dropped_file(self, filename: str, data: bytes) -> dict[str, Any]:
        safe_rel = filename.replace("\\", "/").lstrip("/")
        base_name = os.path.basename(safe_rel) or "file"
        item_id = _random_id(8)
        dest_dir = DROP_TEMP_DIR / item_id
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest_path = dest_dir / base_name
        dest_path.write_bytes(data)
        item = {
            "id": item_id,
            "path": str(dest_path),
            "name": base_name,
            "display_name": safe_rel or base_name,
            "size": len(data),
            "is_temp": True,
        }
        with self.lock:
            self.staged.append(item)
        return item

    def remove_staged(self, item_id: str) -> None:
        with self.lock:
            remaining = []
            for item in self.staged:
                if item["id"] == item_id:
                    if item.get("is_temp"):
                        try:
                            shutil.rmtree(Path(item["path"]).parent, ignore_errors=True)
                        except Exception:
                            pass
                else:
                    remaining.append(item)
            self.staged = remaining

    def clear_staged(self) -> None:
        with self.lock:
            for item in self.staged:
                if item.get("is_temp"):
                    try:
                        shutil.rmtree(Path(item["path"]).parent, ignore_errors=True)
                    except Exception:
                        pass
            self.staged = []

    def start_share(self, title: str, pin: str, auto_shorten: bool) -> None:
        with self.lock:
            if self.share["status"] in ("packing", "uploading", "stopping"):
                raise R2Error("目前正在處理中，請稍候。")
            if not self.staged:
                raise R2Error("請先加入至少一個檔案或資料夾。")
            items = list(self.staged)
            old_prefix = self.share["prefix"] if self.share["status"] == "active" else ""
            client = self.get_r2_client()
            self.cancel_flag = False
            self.share.update(
                {
                    "status": "packing",
                    "title": title.strip() or "課堂教材下載",
                    "pin": pin.strip(),
                    "message": "正在準備檔案...",
                    "error": "",
                    "uploaded_bytes": 0,
                    "total_bytes": sum(i["size"] for i in items),
                    "percent": 0.0,
                    "speed_mbps": 0.0,
                    "current_file": "",
                    "file_count": len(items),
                }
            )

        thread = threading.Thread(
            target=self._run_share_worker,
            args=(client, items, title.strip() or "課堂教材下載", pin.strip(), auto_shorten, old_prefix),
            daemon=True,
        )
        thread.start()

    def _run_share_worker(
        self,
        client: R2Client,
        items: list[dict[str, Any]],
        title: str,
        pin: str,
        auto_shorten: bool,
        old_prefix: str,
    ) -> None:
        zip_temp_path: Optional[Path] = None
        session_id = _random_id(6)
        prefix = f"s/{session_id}/"
        created_at = datetime.datetime.now().strftime("%Y/%m/%d %H:%M")

        try:
            # Record session immediately so even if interrupted, cleanup can find it
            tracked = load_tracked_sessions()
            tracked.append({"session_id": session_id, "prefix": prefix, "created_at": created_at, "title": title})
            save_tracked_sessions(tracked)

            use_public_page = bool(client.public_base_url)
            need_zip = len(items) > 1

            # Build uncompressed ZIP bundle when multiple files are shared (zero CPU overhead)
            zip_size = 0
            zip_display_name = f"{title}.zip".replace("/", "_").replace("\\", "_")
            if need_zip:
                with self.lock:
                    self.share["status"] = "packing"
                    self.share["message"] = f"正在打包 {len(items)} 個檔案為 ZIP（零延遲模式）..."
                zip_temp_path = DROP_TEMP_DIR / f"bundle_{session_id}.zip"
                with zipfile.ZipFile(zip_temp_path, "w", compression=zipfile.ZIP_STORED) as zf:
                    used_names: set[str] = set()
                    for item in items:
                        arcname = item["display_name"]
                        if arcname in used_names:
                            stem, ext = os.path.splitext(arcname)
                            arcname = f"{stem}_{item['id'][:4]}{ext}"
                        used_names.add(arcname)
                        zf.write(item["path"], arcname=arcname)
                zip_size = zip_temp_path.stat().st_size

            # Prepare upload queue
            upload_tasks: list[tuple[str, str, str, int]] = []  # (r2_key, local_path, download_name, size)
            manifest_files: list[dict[str, Any]] = []
            zip_info: Optional[dict[str, Any]] = None

            if use_public_page:
                sub_prefix = f"{compute_pin_token(session_id, pin)}/" if pin else ""
                for idx, item in enumerate(items, start=1):
                    safe_name = f"{idx:03d}_{item['name']}"
                    rel_path = f"files/{safe_name}"
                    r2_key = f"{prefix}{sub_prefix}{rel_path}"
                    upload_tasks.append((r2_key, item["path"], item["name"], item["size"]))
                    manifest_files.append(
                        {
                            "name": item["name"],
                            "display_name": item["display_name"],
                            "size": item["size"],
                            "path": urllib.parse.quote(rel_path, safe="/-_.~"),
                        }
                    )
                if need_zip and zip_temp_path:
                    zip_rel = "bundle.zip"
                    upload_tasks.append((f"{prefix}{sub_prefix}{zip_rel}", str(zip_temp_path), zip_display_name, zip_size))
                    zip_info = {
                        "name": zip_display_name,
                        "size": zip_size,
                        "path": zip_rel,
                    }
            else:
                # Private bucket fallback: upload single file or single ZIP and generate 24h presigned URL
                if need_zip and zip_temp_path:
                    r2_key = f"{prefix}bundle.zip"
                    upload_tasks.append((r2_key, str(zip_temp_path), zip_display_name, zip_size))
                else:
                    item = items[0]
                    r2_key = f"{prefix}{item['name']}"
                    upload_tasks.append((r2_key, item["path"], item["name"], item["size"]))

            total_upload_bytes = sum(t[3] for t in upload_tasks)
            completed_bytes = 0
            start_ts = time.monotonic()

            with self.lock:
                self.share["status"] = "uploading"
                self.share["total_bytes"] = total_upload_bytes
                self.share["uploaded_bytes"] = 0
                self.share["message"] = "正在上傳至 Cloudflare R2..."

            for r2_key, local_path, dl_name, fsize in upload_tasks:
                with self.lock:
                    self.share["current_file"] = dl_name

                def _on_progress(sent: int, _total: int, base: int = completed_bytes) -> None:
                    now_sent = base + sent
                    elapsed = max(time.monotonic() - start_ts, 0.05)
                    speed_mb_s = (now_sent / (1024 * 1024)) / elapsed
                    pct = (now_sent / total_upload_bytes * 100.0) if total_upload_bytes > 0 else 100.0
                    with self.lock:
                        self.share["uploaded_bytes"] = now_sent
                        self.share["percent"] = round(min(pct, 99.5), 1)
                        self.share["speed_mbps"] = round(speed_mb_s, 2)

                client.upload_file(
                    key=r2_key,
                    file_path=local_path,
                    download_filename=dl_name,
                    progress_cb=_on_progress,
                    cancel_check=lambda: self.cancel_flag,
                )
                completed_bytes += fsize

            # Upload manifest + student HTML page for public bucket mode
            if use_public_page:
                sub_prefix = f"{compute_pin_token(session_id, pin)}/" if pin else ""
                manifest_bytes = build_manifest(title=title, created_at=created_at, files=manifest_files, zip_info=zip_info)
                client.put_bytes(
                    key=f"{prefix}{sub_prefix}manifest.json",
                    data=manifest_bytes,
                    content_type="application/json; charset=utf-8",
                    cache_control="no-store",
                )
                html_bytes = build_student_index_html(
                    session_id=session_id,
                    title=title,
                    created_at=created_at,
                    requires_pin=bool(pin),
                    manifest_rel_path="manifest.json",
                )
                index_key = f"{prefix}index.html"
                client.put_bytes(
                    key=index_key,
                    data=html_bytes,
                    content_type="text/html; charset=utf-8",
                    cache_control="no-store",
                )
                share_url, is_direct_short = _build_public_share_url(client, session_id, index_key)
                if is_direct_short:
                    client.put_bytes(
                        key="s/latest.json",
                        data=_build_latest_pointer_bytes(session_id, created_at),
                        content_type="application/json; charset=utf-8",
                        cache_control="no-store",
                    )
                mode = "public_page"
            else:
                target_key, _, target_dl_name, _ = upload_tasks[0]
                share_url = client.generate_presigned_get_url(
                    key=target_key,
                    expires_in=86400,
                    download_filename=target_dl_name,
                )
                is_direct_short = False
                mode = "presigned"

            short_url = "" if is_direct_short else (_shorten_url(share_url) if auto_shorten else "")

            # Clean up previous active session if teacher clicked "更新分享"
            if old_prefix:
                try:
                    client.delete_prefix(old_prefix)
                    tracked = [s for s in load_tracked_sessions() if s.get("prefix") != old_prefix]
                    save_tracked_sessions(tracked)
                except Exception:
                    pass

            with self.lock:
                self.share.update(
                    {
                        "status": "active",
                        "session_id": session_id,
                        "prefix": prefix,
                        "mode": mode,
                        "share_url": share_url,
                        "short_url": short_url,
                        "root_url": client.public_base_url.rstrip("/") if is_direct_short else "",
                        "is_direct_short": is_direct_short,
                        "percent": 100.0,
                        "uploaded_bytes": total_upload_bytes,
                        "current_file": "",
                        "message": "分享中！學員打開連結即可高速下載",
                        "error": "",
                        "started_at": created_at,
                    }
                )
        except Exception as exc:
            # Clean up partial uploads on failure or cancel
            try:
                client.delete_prefix(prefix)
                tracked = [s for s in load_tracked_sessions() if s.get("prefix") != prefix]
                save_tracked_sessions(tracked)
            except Exception:
                pass
            with self.lock:
                self.share.update(
                    {
                        "status": "error",
                        "error": str(exc),
                        "message": "",
                        "current_file": "",
                    }
                )
        finally:
            if zip_temp_path and zip_temp_path.exists():
                try:
                    zip_temp_path.unlink()
                except Exception:
                    pass

    def stop_share(self) -> int:
        with self.lock:
            status = self.share["status"]
            if status in ("packing", "uploading"):
                self.cancel_flag = True
                return 0
            prefix = self.share.get("prefix", "")
            was_direct_short = bool(self.share.get("is_direct_short"))
            if not prefix:
                self.share["status"] = "idle"
                return 0
            self.share["status"] = "stopping"
            self.share["message"] = "正在清除雲端檔案..."
            client = self.get_r2_client()

        deleted = client.delete_prefix(prefix)
        try:
            if was_direct_short:
                client.delete_prefix("s/latest.json")
        except Exception:
            pass
        tracked = [s for s in load_tracked_sessions() if s.get("prefix") != prefix]
        save_tracked_sessions(tracked)

        with self.lock:
            self.share.update(
                {
                    "status": "idle",
                    "session_id": "",
                    "prefix": "",
                    "share_url": "",
                    "short_url": "",
                    "root_url": "",
                    "is_direct_short": False,
                    "message": f"已停止分享並清除 {deleted} 個雲端檔案。",
                    "error": "",
                    "percent": 0.0,
                    "uploaded_bytes": 0,
                    "total_bytes": 0,
                    "current_file": "",
                }
            )
        return deleted

    def cleanup_leftover_sessions(self) -> int:
        client = self.get_r2_client()
        tracked = load_tracked_sessions()
        active_id = self.share.get("session_id", "")
        total_deleted = 0
        remaining = []
        for s in tracked:
            if s.get("session_id") == active_id:
                remaining.append(s)
                continue
            prefix = s.get("prefix", "")
            if prefix:
                total_deleted += client.delete_prefix(prefix)
        save_tracked_sessions(remaining)
        return total_deleted


STATE = AppState()


def _pick_files_dialog() -> list[str]:
    import tkinter as tk
    from tkinter import filedialog

    with STATE.dialog_lock:
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        try:
            paths = filedialog.askopenfilenames(title="選擇要分享給學員的檔案")
            return list(paths) if paths else []
        finally:
            root.destroy()


def _pick_folder_dialog() -> str:
    import tkinter as tk
    from tkinter import filedialog

    with STATE.dialog_lock:
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        try:
            folder = filedialog.askdirectory(title="選擇要分享的教材資料夾")
            return folder or ""
        finally:
            root.destroy()


class RequestHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        # Keep console quiet in desktop mode
        pass

    def _send_json(self, payload: Any, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or "0")
        raw = self.rfile.read(length) if length > 0 else b"{}"
        return json.loads(raw.decode("utf-8"))

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/" or path == "/index.html":
            index_file = UI_DIR / "index.html"
            if not index_file.exists():
                self._send_json({"error": "UI index.html not found"}, 404)
                return
            data = index_file.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
            return

        if path in ("/soil-share-icon.svg", "/soil-share-logo.svg"):
            asset_file = UI_DIR / path.lstrip("/")
            if not asset_file.exists():
                self._send_json({"error": "Asset not found"}, 404)
                return
            data = asset_file.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "image/svg+xml; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
            return

        if path == "/api/state":
            self._send_json(STATE.snapshot())
            return

        if path == "/api/config":
            with STATE.lock:
                self._send_json(dict(STATE.config))
            return

        if path == "/api/qr.svg":
            qs = urllib.parse.parse_qs(parsed.query)
            text = (qs.get("data") or [""])[0].strip()
            if not text:
                with STATE.lock:
                    share = STATE.share
                    text = (
                        share.get("root_url")
                        or share.get("short_url")
                        or share.get("share_url")
                        or ""
                    )
            if not text:
                self._send_json({"ok": False, "error": "目前沒有可產生 QR Code 的分享連結"}, 400)
                return
            try:
                svg_bytes = render_qr_svg(text).encode("utf-8")
            except QRError as exc:
                self._send_json({"ok": False, "error": str(exc)}, 400)
                return
            self.send_response(200)
            self.send_header("Content-Type", "image/svg+xml; charset=utf-8")
            self.send_header("Content-Length", str(len(svg_bytes)))
            self.send_header("Cache-Control", "no-store")
            if (qs.get("download") or [""])[0] == "1":
                self.send_header("Content-Disposition", 'attachment; filename="soil-share-qr.svg"')
            self.end_headers()
            self.wfile.write(svg_bytes)
            return

        self._send_json({"error": "Not found"}, 404)

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        try:
            if path == "/api/config":
                body = self._read_json()
                with STATE.lock:
                    for key in DEFAULT_CONFIG:
                        if key in body:
                            STATE.config[key] = body[key]
                    save_config(STATE.config)
                self._send_json({"ok": True, "state": STATE.snapshot()})
                return

            if path == "/api/config/export-code":
                body = self._read_json()
                with STATE.lock:
                    src = dict(STATE.config)
                # Allow exporting unsaved form values if provided
                for key in ("account_id", "bucket", "access_key_id", "secret_access_key", "public_base_url"):
                    if key in body:
                        src[key] = body[key]
                passphrase = str(body.get("passphrase", ""))
                code = encode_setup_code(src, passphrase=passphrase)
                self._send_json({"ok": True, "code": code, "encrypted": bool(passphrase.strip())})
                return

            if path == "/api/config/import-code":
                body = self._read_json()
                code = str(body.get("code", ""))
                passphrase = str(body.get("passphrase", ""))
                decoded = decode_setup_code(code, passphrase=passphrase)
                with STATE.lock:
                    for key, val in decoded.items():
                        STATE.config[key] = val
                    save_config(STATE.config)
                test_msg = ""
                test_ok = False
                try:
                    client = STATE.get_r2_client(decoded)
                    res = client.test_connection()
                    test_msg = res["message"]
                    test_ok = True
                except R2Error as exc:
                    test_msg = str(exc)
                self._send_json(
                    {
                        "ok": True,
                        "config": decoded,
                        "test_ok": test_ok,
                        "test_message": test_msg,
                        "state": STATE.snapshot(),
                    }
                )
                return

            if path == "/api/test-connection":
                body = self._read_json()
                client = STATE.get_r2_client(body)
                result = client.test_connection()
                self._send_json({"ok": True, "message": result["message"]})
                return

            if path == "/api/setup-lifecycle":
                body = self._read_json()
                client = STATE.get_r2_client(body)
                days = int(body.get("days", 1))
                client.set_auto_expire_lifecycle(days=days)
                self._send_json({"ok": True, "message": f"已成功設定：{days} 天後自動清除殘留的課堂檔案。"})
                return

            if path == "/api/pick-files":
                paths = _pick_files_dialog()
                added = STATE.add_local_paths(paths)
                self._send_json({"ok": True, "added": len(added), "state": STATE.snapshot()})
                return

            if path == "/api/pick-folder":
                folder = _pick_folder_dialog()
                added = STATE.add_local_paths([folder]) if folder else []
                self._send_json({"ok": True, "added": len(added), "state": STATE.snapshot()})
                return

            if path == "/api/upload-dropped":
                length = int(self.headers.get("Content-Length", "0") or "0")
                filename = urllib.parse.unquote(self.headers.get("X-Filename", "file"))
                data = self.rfile.read(length)
                item = STATE.add_dropped_file(filename, data)
                self._send_json({"ok": True, "item": item, "state": STATE.snapshot()})
                return

            if path == "/api/staged/remove":
                body = self._read_json()
                STATE.remove_staged(str(body.get("id", "")))
                self._send_json({"ok": True, "state": STATE.snapshot()})
                return

            if path == "/api/staged/clear":
                STATE.clear_staged()
                self._send_json({"ok": True, "state": STATE.snapshot()})
                return

            if path == "/api/share/start":
                body = self._read_json()
                STATE.start_share(
                    title=str(body.get("title", "課堂教材下載")),
                    pin=str(body.get("pin", "")),
                    auto_shorten=bool(body.get("auto_shorten", True)),
                )
                self._send_json({"ok": True, "state": STATE.snapshot()})
                return

            if path == "/api/share/stop":
                deleted = STATE.stop_share()
                self._send_json({"ok": True, "deleted": deleted, "state": STATE.snapshot()})
                return

            if path == "/api/share/shorten":
                with STATE.lock:
                    url = STATE.share.get("share_url", "")
                    is_direct_short = bool(STATE.share.get("is_direct_short"))
                if not url:
                    raise R2Error("目前沒有進行中的分享連結。")
                if is_direct_short:
                    self._send_json({"ok": True, "short_url": "", "state": STATE.snapshot()})
                    return
                short = _shorten_url(url)
                if not short:
                    raise R2Error("無法連線到短網址服務，請直接使用原公開連結。")
                with STATE.lock:
                    STATE.share["short_url"] = short
                self._send_json({"ok": True, "short_url": short, "state": STATE.snapshot()})
                return

            if path == "/api/heartbeat":
                LIFECYCLE.mark_heartbeat()
                self._send_json({"ok": True})
                return

            if path == "/api/window-close":
                # Drain optional beacon body cleanly
                length = int(self.headers.get("Content-Length", "0") or "0")
                if length > 0:
                    self.rfile.read(length)
                LIFECYCLE.mark_window_close(grace_seconds=3.0)
                self._send_json({"ok": True})
                return

            if path == "/api/sessions/cleanup":
                deleted = STATE.cleanup_leftover_sessions()
                self._send_json({"ok": True, "deleted": deleted, "state": STATE.snapshot()})
                return

            self._send_json({"error": "Not found"}, 404)
        except SetupCodeError as exc:
            self._send_json({"ok": False, "error": str(exc), "needs_passphrase": exc.needs_passphrase}, 400)
        except R2Error as exc:
            self._send_json({"ok": False, "error": str(exc)}, 400)
        except Exception as exc:
            self._send_json({"ok": False, "error": f"系統錯誤：{exc}"}, 500)


class _LifecycleMonitor:
    """Tracks desktop UI window heartbeats so backend exits cleanly when window closes."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.saw_client = False
        self.last_heartbeat = time.monotonic()
        self.close_deadline: Optional[float] = None

    def mark_heartbeat(self) -> None:
        with self.lock:
            self.saw_client = True
            self.last_heartbeat = time.monotonic()
            self.close_deadline = None

    def mark_window_close(self, grace_seconds: float = 3.0) -> None:
        with self.lock:
            if self.saw_client:
                self.close_deadline = time.monotonic() + grace_seconds

    def should_shutdown(self, idle_timeout: float = 180.0, now: Optional[float] = None) -> bool:
        ts = time.monotonic() if now is None else now
        with self.lock:
            if not self.saw_client:
                return False
            if self.close_deadline is not None and ts >= self.close_deadline:
                return True
            if (ts - self.last_heartbeat) >= idle_timeout:
                return True
            return False


LIFECYCLE = _LifecycleMonitor()


def _find_free_port(preferred: int = 18765) -> int:
    for port in (preferred, 0):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return s.getsockname()[1]
            except OSError:
                continue
    return 0


def _launch_desktop_window(url: str) -> None:
    """Open the UI in a clean standalone app window using Edge/Chrome App Mode."""
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    for exe in candidates:
        if os.path.exists(exe):
            try:
                subprocess.Popen(
                    [exe, f"--app={url}", "--window-size=1080,720"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                return
            except Exception:
                pass
    webbrowser.open(url)


def main() -> None:
    parser = argparse.ArgumentParser(description="SOIL Share 課堂雲端快傳")
    parser.add_argument("--port", type=int, default=18765, help="Local port (default: 18765)")
    parser.add_argument("--no-browser", action="store_true", help="Run server without opening desktop window")
    args = parser.parse_args()

    port = _find_free_port(args.port)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), RequestHandler)
    url = f"http://127.0.0.1:{port}"
    if sys.stdout is not None:
        try:
            print(f"SOIL Share 已啟動：{url}", flush=True)
        except Exception:
            pass

    if not args.no_browser:
        threading.Timer(0.4, _launch_desktop_window, args=(url,)).start()

        def _watchdog() -> None:
            while True:
                time.sleep(1.0)
                with STATE.lock:
                    busy = STATE.share.get("status") in ("packing", "uploading", "stopping")
                if not busy and LIFECYCLE.should_shutdown():
                    server.shutdown()
                    return

        threading.Thread(target=_watchdog, daemon=True).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        shutil.rmtree(DROP_TEMP_DIR, ignore_errors=True)


if __name__ == "__main__":
    main()

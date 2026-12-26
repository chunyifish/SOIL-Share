"""Automated tests for SOIL Share (SigV4 signing, student page, and local API)."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.request
import http.server
from pathlib import Path

from r2_client import R2Client, _content_disposition_attachment, _encode_uri_path
from setup_code import SetupCodeError, decode_setup_code, encode_setup_code
from student_page import build_manifest, build_student_index_html, compute_pin_token
import app as classdrop_app


class TestR2Client(unittest.TestCase):
    def test_encode_uri_path_unicode(self):
        encoded = _encode_uri_path("/my-bucket/s/abc123/files/001_第一課 講義.pdf")
        self.assertTrue(encoded.startswith("/my-bucket/s/abc123/files/001_"))
        self.assertNotIn(" ", encoded)
        self.assertIn("%20", encoded)

    def test_content_disposition_unicode(self):
        header = _content_disposition_attachment("講義_Day1.pdf")
        self.assertIn("attachment;", header)
        self.assertIn("filename*=UTF-8''", header)

    def test_presigned_url_shape(self):
        client = R2Client(
            account_id="0123456789abcdef0123456789abcdef",
            access_key_id="AKIAEXAMPLE",
            secret_access_key="SECRETEXAMPLE",
            bucket="classdrop-files",
        )
        url = client.generate_presigned_get_url(
            "s/test01/bundle.zip",
            expires_in=3600,
            download_filename="課堂教材.zip",
        )
        self.assertTrue(url.startswith("https://0123456789abcdef0123456789abcdef.r2.cloudflarestorage.com/classdrop-files/s/test01/bundle.zip?"))
        self.assertIn("X-Amz-Algorithm=AWS4-HMAC-SHA256", url)
        self.assertIn("X-Amz-Signature=", url)
        self.assertIn("response-content-disposition=", url)

    def test_public_url(self):
        client = R2Client("acc", "ak", "sk", "bkt", public_base_url="https://pub-123.r2.dev/")
        self.assertEqual(client.public_url_for("s/ab12/index.html"), "https://pub-123.r2.dev/s/ab12/index.html")


class TestStudentPage(unittest.TestCase):
    def test_pin_token_deterministic(self):
        t1 = compute_pin_token("abc123", "4821")
        t2 = compute_pin_token("abc123", "4821")
        t3 = compute_pin_token("abc123", "9999")
        self.assertEqual(t1, t2)
        self.assertEqual(len(t1), 16)
        self.assertNotEqual(t1, t3)

    def test_build_student_html_and_manifest(self):
        manifest = build_manifest(
            title="Python 基礎課",
            created_at="2026/12/26 10:00",
            files=[{"name": "slides.pdf", "display_name": "slides.pdf", "size": 1024, "path": "files/001_slides.pdf"}],
            zip_info={"name": "Python 基礎課.zip", "size": 2048, "path": "bundle.zip"},
        )
        parsed = json.loads(manifest.decode("utf-8"))
        self.assertEqual(parsed["title"], "Python 基礎課")
        self.assertEqual(len(parsed["files"]), 1)

        html_bytes = build_student_index_html(
            session_id="abc123",
            title="Python 基礎課",
            created_at="2026/12/26 10:00",
            requires_pin=True,
        )
        html_text = html_bytes.decode("utf-8")
        self.assertIn("Python 基礎課", html_text)
        self.assertIn("const REQUIRES_PIN = true;", html_text)


class TestLocalServerAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), classdrop_app.RequestHandler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_index_and_state_and_drop_upload(self):
        base = f"http://127.0.0.1:{self.port}"
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(base + "/") as resp:
            self.assertEqual(resp.status, 200)
            html = resp.read().decode("utf-8")
            self.assertIn("SOIL Share", html)

        for asset in ("/soil-share-icon.svg", "/soil-share-logo.svg"):
            with opener.open(base + asset) as resp:
                self.assertEqual(resp.status, 200)
                self.assertIn("image/svg+xml", resp.headers.get("Content-Type", ""))
                self.assertIn("<svg", resp.read().decode("utf-8"))

        with opener.open(base + "/api/state") as resp:
            state = json.loads(resp.read().decode("utf-8"))
            self.assertIn("staged", state)
            self.assertIn("share", state)

        # Simulate drag-and-drop file upload
        req = urllib.request.Request(
            base + "/api/upload-dropped",
            data=b"hello classroom!",
            headers={"X-Filename": "demo.txt"},
            method="POST",
        )
        with opener.open(req) as resp:
            res = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(res["ok"])
            self.assertEqual(res["item"]["name"], "demo.txt")
            item_id = res["item"]["id"]

        # Remove the staged item
        req2 = urllib.request.Request(
            base + "/api/staged/remove",
            data=json.dumps({"id": item_id}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(req2) as resp:
            res2 = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(res2["ok"])
            self.assertEqual(len(res2["state"]["staged"]), 0)


class _FakeResp:
    def __init__(self, text: str):
        self._data = text.encode("utf-8")

    def read(self) -> bytes:
        return self._data

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class TestShortenUrl(unittest.TestCase):
    SAMPLE = "https://pub-example.r2.dev/s/abc123/index.html"

    def test_prefers_isgd_direct_redirect(self):
        calls = []

        def fake_open(req, timeout=0):
            calls.append(req.full_url)
            return _FakeResp("https://is.gd/soil7A\n")

        self.assertEqual(classdrop_app._shorten_url(self.SAMPLE, opener=fake_open), "https://is.gd/soil7A")
        self.assertEqual(len(calls), 1)
        self.assertTrue(calls[0].startswith("https://is.gd/create.php?format=simple&url="))

    def test_falls_back_to_tinyurl_when_isgd_invalid(self):
        calls = []

        def fake_open(req, timeout=0):
            calls.append(req.full_url)
            if "is.gd" in req.full_url:
                return _FakeResp("<html>Rate limited</html>")
            return _FakeResp("https://tinyurl.com/soilshare1")

        self.assertEqual(
            classdrop_app._shorten_url(self.SAMPLE, opener=fake_open),
            "https://tinyurl.com/soilshare1",
        )
        self.assertEqual(len(calls), 2)
        self.assertTrue(calls[1].startswith("https://tinyurl.com/api-create.php?url="))

    def test_rejects_non_http_and_handles_failures(self):
        called = False

        def fake_open(req, timeout=0):
            nonlocal called
            called = True
            raise OSError("network down")

        self.assertEqual(classdrop_app._shorten_url("javascript:alert(1)", opener=fake_open), "")
        self.assertFalse(called)
        self.assertEqual(classdrop_app._shorten_url(self.SAMPLE, opener=fake_open), "")
        self.assertTrue(called)

    def test_rejects_non_shorter_url(self):
        def fake_open(req, timeout=0):
            return _FakeResp("https://is.gd/abcdefghij123456")

        self.assertEqual(classdrop_app._shorten_url("https://a.co/x", opener=fake_open), "")


class TestWorkerShortUrl(unittest.TestCase):
    def test_worker_url_returns_direct_short_link(self):
        client = R2Client("acc", "ak", "sk", "soil-share-files", public_base_url="https://soil-share.demo.workers.dev/")
        url, is_direct = classdrop_app._build_public_share_url(client, "jjkdam", "s/jjkdam/index.html")
        self.assertEqual(url, "https://soil-share.demo.workers.dev/jjkdam")
        self.assertTrue(is_direct)

    def test_r2_dev_url_uses_full_index_path(self):
        client = R2Client("acc", "ak", "sk", "soil-share-files", public_base_url="https://pub-12345.r2.dev")
        url, is_direct = classdrop_app._build_public_share_url(client, "jjkdam", "s/jjkdam/index.html")
        self.assertEqual(url, "https://pub-12345.r2.dev/s/jjkdam/index.html")
        self.assertFalse(is_direct)

    def test_latest_pointer_payload(self):
        raw = classdrop_app._build_latest_pointer_bytes("k7m9p2", "2026/12/26 15:05")
        data = json.loads(raw.decode("utf-8"))
        self.assertEqual(data["session_id"], "k7m9p2")
        self.assertEqual(data["updated_at"], "2026/12/26 15:05")


class TestSetupCode(unittest.TestCase):
    SAMPLE_CFG = {
        "account_id": "0123456789abcdef0123456789abcdef",
        "bucket": "soil-share-files",
        "access_key_id": "AKEXAMPLE123",
        "secret_access_key": "SKEXAMPLE456",
        "public_base_url": "https://soil-share.demo.workers.dev",
    }

    def test_plain_roundtrip(self):
        code = encode_setup_code(self.SAMPLE_CFG)
        self.assertTrue(code.startswith("SOILSHARE1."))
        # Tolerates accidental whitespace/newlines
        decoded = decode_setup_code(code[:20] + "\n  " + code[20:])
        self.assertEqual(decoded, self.SAMPLE_CFG)

    def test_encrypted_roundtrip_and_wrong_password(self):
        code = encode_setup_code(self.SAMPLE_CFG, passphrase="my-secret-pass")
        self.assertTrue(code.startswith("SOILSHARE1E."))
        # Does not expose plaintext secrets
        self.assertNotIn("SKEXAMPLE456", code)
        self.assertNotIn("soil-share-files", code)

        # Missing passphrase flags needs_passphrase
        with self.assertRaises(SetupCodeError) as ctx:
            decode_setup_code(code)
        self.assertTrue(ctx.exception.needs_passphrase)

        # Wrong passphrase rejected
        with self.assertRaises(SetupCodeError):
            decode_setup_code(code, passphrase="wrong")

        # Tampered ciphertext rejected
        tampered = code[:-2] + ("A" if code[-2] != "A" else "B") + code[-1]
        with self.assertRaises(SetupCodeError):
            decode_setup_code(tampered, passphrase="my-secret-pass")

        decoded = decode_setup_code(code, passphrase="my-secret-pass")
        self.assertEqual(decoded, self.SAMPLE_CFG)

    def test_raw_json_import(self):
        decoded = decode_setup_code(json.dumps(self.SAMPLE_CFG))
        self.assertEqual(decoded, self.SAMPLE_CFG)

    def test_rejects_incomplete_or_invalid_code(self):
        with self.assertRaises(SetupCodeError):
            encode_setup_code({"account_id": "only-acc"})
        with self.assertRaises(SetupCodeError):
            decode_setup_code("NOTACODE")


class TestLegacyDataMigration(unittest.TestCase):
    def test_copies_missing_config_without_overwriting(self):
        with tempfile.TemporaryDirectory() as td:
            legacy = Path(td) / "ClassDropR2"
            new_dir = Path(td) / "SOILShare"
            legacy.mkdir()
            new_dir.mkdir()
            (legacy / "config.json").write_text('{"bucket":"old"}', encoding="utf-8")
            (legacy / "sessions.json").write_text('[{"id":"s1"}]', encoding="utf-8")
            # Pre-existing new config must NOT be overwritten
            (new_dir / "config.json").write_text('{"bucket":"new"}', encoding="utf-8")

            classdrop_app._migrate_legacy_data(legacy, new_dir)

            self.assertEqual((new_dir / "config.json").read_text(encoding="utf-8"), '{"bucket":"new"}')
            self.assertEqual((new_dir / "sessions.json").read_text(encoding="utf-8"), '[{"id":"s1"}]')


class TestLifecycleMonitor(unittest.TestCase):
    def test_window_close_and_refresh_heartbeat(self):
        mon = classdrop_app._LifecycleMonitor()
        # Never shuts down before first client connects
        self.assertFalse(mon.should_shutdown(idle_timeout=1.0, now=mon.last_heartbeat + 999))

        mon.mark_heartbeat()
        self.assertFalse(mon.should_shutdown(idle_timeout=180.0, now=mon.last_heartbeat + 5))

        # Simulated F5 refresh: close beacon followed quickly by heartbeat cancels shutdown
        mon.mark_window_close(grace_seconds=3.0)
        self.assertFalse(mon.should_shutdown(idle_timeout=180.0, now=mon.last_heartbeat + 1.0))
        mon.mark_heartbeat()
        self.assertFalse(mon.should_shutdown(idle_timeout=180.0, now=mon.last_heartbeat + 10.0))

        # Actual window close: shuts down once grace period expires
        mon.mark_window_close(grace_seconds=3.0)
        self.assertTrue(mon.should_shutdown(idle_timeout=180.0, now=mon.last_heartbeat + 3.1))

    def test_heartbeat_endpoints(self):
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), classdrop_app.RequestHandler)
        port = server.server_address[1]
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        try:
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            for ep in ("/api/heartbeat", "/api/window-close"):
                req = urllib.request.Request(f"http://127.0.0.1:{port}{ep}", data=b"{}", method="POST")
                with opener.open(req) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertTrue(json.loads(resp.read().decode("utf-8"))["ok"])
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()

"""
Cloudflare R2 (S3-compatible) client using only Python standard library.
Implements AWS Signature Version 4 over HTTPS with streaming upload progress.
"""

from __future__ import annotations

import datetime
import hashlib
import hmac
import http.client
import mimetypes
import os
import ssl
import urllib.parse
import xml.etree.ElementTree as ET
from typing import Callable, Optional


ProgressCallback = Callable[[int, int], None]


class R2Error(Exception):
    """Raised when an R2 API call fails."""

    def __init__(self, message: str, status: Optional[int] = None, body: str = ""):
        super().__init__(message)
        self.status = status
        self.body = body


def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _hmac_sha256(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()


def _signing_key(secret_key: str, date_stamp: str, region: str = "auto", service: str = "s3") -> bytes:
    k_date = _hmac_sha256(("AWS4" + secret_key).encode("utf-8"), date_stamp)
    k_region = _hmac_sha256(k_date, region)
    k_service = _hmac_sha256(k_region, service)
    return _hmac_sha256(k_service, "aws4_request")


def _encode_uri_path(path: str) -> str:
    # S3 SigV4 requires each path segment to be RFC3986 percent-encoded, preserving '/'
    return urllib.parse.quote(path, safe="/-_.~")


def _canonical_query_string(params: dict[str, str]) -> str:
    if not params:
        return ""
    items = sorted(params.items(), key=lambda kv: (kv[0], kv[1]))
    return "&".join(
        f"{urllib.parse.quote(k, safe='-_.~')}={urllib.parse.quote(v, safe='-_.~')}"
        for k, v in items
    )


def _content_disposition_attachment(filename: str) -> str:
    """Build RFC 5987 Content-Disposition header for Unicode filenames."""
    ascii_fallback = "".join(c if 32 <= ord(c) < 127 and c not in '"\\;' else "_" for c in filename).strip()
    if not ascii_fallback:
        ascii_fallback = "download"
    encoded = urllib.parse.quote(filename, safe="")
    return f'attachment; filename="{ascii_fallback}"; filename*=UTF-8\'\'{encoded}'


class R2Client:
    """Lightweight Cloudflare R2 client with zero external dependencies."""

    def __init__(
        self,
        account_id: str,
        access_key_id: str,
        secret_access_key: str,
        bucket: str,
        public_base_url: str = "",
        timeout: int = 60,
    ):
        self.account_id = account_id.strip()
        self.access_key_id = access_key_id.strip()
        self.secret_access_key = secret_access_key.strip()
        self.bucket = bucket.strip()
        self.public_base_url = public_base_url.strip().rstrip("/")
        self.timeout = timeout
        self.region = "auto"
        self.service = "s3"
        self.host = f"{self.account_id}.r2.cloudflarestorage.com"
        self._ssl_ctx = ssl.create_default_context()

    def _sign_headers(
        self,
        method: str,
        canonical_uri: str,
        query_params: dict[str, str],
        extra_headers: dict[str, str],
        payload_hash: str,
    ) -> dict[str, str]:
        now = datetime.datetime.now(datetime.timezone.utc)
        amz_date = now.strftime("%Y%m%dT%H%M%SZ")
        date_stamp = now.strftime("%Y%m%d")

        headers: dict[str, str] = {
            "host": self.host,
            "x-amz-content-sha256": payload_hash,
            "x-amz-date": amz_date,
        }
        for k, v in extra_headers.items():
            headers[k.lower()] = v.strip()

        sorted_keys = sorted(headers.keys())
        canonical_headers = "".join(f"{k}:{headers[k]}\n" for k in sorted_keys)
        signed_headers = ";".join(sorted_keys)
        canonical_qs = _canonical_query_string(query_params)

        canonical_request = "\n".join(
            [
                method,
                canonical_uri,
                canonical_qs,
                canonical_headers,
                signed_headers,
                payload_hash,
            ]
        )

        credential_scope = f"{date_stamp}/{self.region}/{self.service}/aws4_request"
        string_to_sign = "\n".join(
            [
                "AWS4-HMAC-SHA256",
                amz_date,
                credential_scope,
                _sha256_hex(canonical_request.encode("utf-8")),
            ]
        )

        signing_key = _signing_key(self.secret_access_key, date_stamp, self.region, self.service)
        signature = hmac.new(signing_key, string_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()

        authorization = (
            f"AWS4-HMAC-SHA256 Credential={self.access_key_id}/{credential_scope}, "
            f"SignedHeaders={signed_headers}, Signature={signature}"
        )

        out_headers = dict(extra_headers)
        out_headers["Host"] = self.host
        out_headers["x-amz-date"] = amz_date
        out_headers["x-amz-content-sha256"] = payload_hash
        out_headers["Authorization"] = authorization
        return out_headers

    def _request(
        self,
        method: str,
        key: str = "",
        query_params: Optional[dict[str, str]] = None,
        body: bytes = b"",
        extra_headers: Optional[dict[str, str]] = None,
    ) -> tuple[int, dict[str, str], bytes]:
        query_params = query_params or {}
        extra_headers = dict(extra_headers or {})
        raw_path = f"/{self.bucket}" + (f"/{key.lstrip('/')}" if key else "")
        canonical_uri = _encode_uri_path(raw_path)
        payload_hash = _sha256_hex(body)
        if body:
            extra_headers["Content-Length"] = str(len(body))

        headers = self._sign_headers(method, canonical_uri, query_params, extra_headers, payload_hash)
        qs = _canonical_query_string(query_params)
        request_target = f"{canonical_uri}?{qs}" if qs else canonical_uri

        conn = http.client.HTTPSConnection(self.host, 443, timeout=self.timeout, context=self._ssl_ctx)
        try:
            conn.request(method, request_target, body=body if body else None, headers=headers)
            resp = conn.getresponse()
            resp_body = resp.read()
            resp_headers = {k.lower(): v for k, v in resp.getheaders()}
            return resp.status, resp_headers, resp_body
        except Exception as exc:
            raise R2Error(f"連線至 Cloudflare R2 失敗：{exc}") from exc
        finally:
            conn.close()

    def test_connection(self) -> dict[str, str]:
        """Verify credentials and bucket access via ListObjectsV2 (max-keys=1)."""
        status, _, body = self._request("GET", "", query_params={"list-type": "2", "max-keys": "1"})
        if status == 200:
            return {"ok": "true", "message": f"成功連線到儲存桶 {self.bucket}"}
        text = body.decode("utf-8", errors="replace")
        if status == 403:
            raise R2Error("權限驗證失敗（403），請檢查 Access Key ID、Secret Access Key 或 Token 權限。", status, text)
        if status == 404:
            raise R2Error(f"找不到儲存桶「{self.bucket}」（404），請確認 Bucket 名稱與 Account ID。", status, text)
        raise R2Error(f"R2 回傳錯誤（HTTP {status}）：{text[:240]}", status, text)

    def put_bytes(
        self,
        key: str,
        data: bytes,
        content_type: str = "application/octet-stream",
        cache_control: str = "no-store",
        download_filename: Optional[str] = None,
    ) -> None:
        extra_headers = {
            "Content-Type": content_type,
            "Cache-Control": cache_control,
        }
        if download_filename:
            extra_headers["Content-Disposition"] = _content_disposition_attachment(download_filename)
        status, _, body = self._request("PUT", key, body=data, extra_headers=extra_headers)
        if status not in (200, 201):
            raise R2Error(
                f"上傳 {key} 失敗（HTTP {status}）",
                status,
                body.decode("utf-8", errors="replace"),
            )

    def upload_file(
        self,
        key: str,
        file_path: str,
        download_filename: Optional[str] = None,
        progress_cb: Optional[ProgressCallback] = None,
        cancel_check: Optional[Callable[[], bool]] = None,
    ) -> int:
        """Stream a local file to R2 with real-time progress reporting."""
        total_size = os.path.getsize(file_path)
        guessed_type, _ = mimetypes.guess_type(download_filename or file_path)
        content_type = guessed_type or "application/octet-stream"

        raw_path = f"/{self.bucket}/{key.lstrip('/')}"
        canonical_uri = _encode_uri_path(raw_path)
        extra_headers = {
            "Content-Type": content_type,
            "Content-Length": str(total_size),
            "Cache-Control": "no-store",
        }
        if download_filename:
            extra_headers["Content-Disposition"] = _content_disposition_attachment(download_filename)

        # UNSIGNED-PAYLOAD is supported by S3 & Cloudflare R2 over HTTPS, avoiding double-reading large files.
        headers = self._sign_headers("PUT", canonical_uri, {}, extra_headers, "UNSIGNED-PAYLOAD")

        conn = http.client.HTTPSConnection(self.host, 443, timeout=300, context=self._ssl_ctx)
        sent = 0
        chunk_size = 512 * 1024  # 512 KB chunks for smooth progress updates
        try:
            conn.putrequest("PUT", canonical_uri, skip_host=True)
            for k, v in headers.items():
                conn.putheader(k, v)
            conn.endheaders()

            with open(file_path, "rb") as f:
                while True:
                    if cancel_check and cancel_check():
                        raise R2Error("已取消上傳。")
                    chunk = f.read(chunk_size)
                    if not chunk:
                        break
                    conn.send(chunk)
                    sent += len(chunk)
                    if progress_cb:
                        progress_cb(sent, total_size)

            if total_size == 0 and progress_cb:
                progress_cb(0, 0)

            resp = conn.getresponse()
            resp_body = resp.read()
            if resp.status not in (200, 201):
                raise R2Error(
                    f"上傳檔案失敗（HTTP {resp.status}）",
                    resp.status,
                    resp_body.decode("utf-8", errors="replace"),
                )
            return total_size
        except R2Error:
            raise
        except Exception as exc:
            raise R2Error(f"上傳檔案時發生網路錯誤：{exc}") from exc
        finally:
            conn.close()

    def list_objects(self, prefix: str) -> list[str]:
        """List all object keys under the given prefix."""
        keys: list[str] = []
        continuation_token: Optional[str] = None
        while True:
            params = {"list-type": "2", "prefix": prefix}
            if continuation_token:
                params["continuation-token"] = continuation_token
            status, _, body = self._request("GET", "", query_params=params)
            if status != 200:
                raise R2Error(
                    f"讀取雲端檔案清單失敗（HTTP {status}）",
                    status,
                    body.decode("utf-8", errors="replace"),
                )
            root = ET.fromstring(body)
            # Strip XML namespace if present
            ns = ""
            if root.tag.startswith("{"):
                ns = root.tag.split("}")[0] + "}"
            for content in root.findall(f"{ns}Contents"):
                key_el = content.find(f"{ns}Key")
                if key_el is not None and key_el.text:
                    keys.append(key_el.text)
            is_truncated_el = root.find(f"{ns}IsTruncated")
            if is_truncated_el is not None and (is_truncated_el.text or "").lower() == "true":
                token_el = root.find(f"{ns}NextContinuationToken")
                continuation_token = token_el.text if token_el is not None else None
                if not continuation_token:
                    break
            else:
                break
        return keys

    def delete_object(self, key: str) -> None:
        status, _, body = self._request("DELETE", key)
        if status not in (200, 204, 404):
            raise R2Error(
                f"刪除雲端檔案 {key} 失敗（HTTP {status}）",
                status,
                body.decode("utf-8", errors="replace"),
            )

    def delete_prefix(self, prefix: str) -> int:
        """Delete all objects under a prefix. Returns count of deleted objects."""
        keys = self.list_objects(prefix)
        deleted = 0
        for key in keys:
            self.delete_object(key)
            deleted += 1
        return deleted

    def public_url_for(self, key: str) -> str:
        """Return public URL for an object when public_base_url is configured."""
        if not self.public_base_url:
            raise R2Error("尚未設定公開網址（R2.dev 或自訂網域）。")
        encoded_key = _encode_uri_path(key.lstrip("/"))
        return f"{self.public_base_url}/{encoded_key}"

    def generate_presigned_get_url(
        self,
        key: str,
        expires_in: int = 86400,
        download_filename: Optional[str] = None,
    ) -> str:
        """Generate an AWS SigV4 presigned GET URL (works even on private buckets)."""
        now = datetime.datetime.now(datetime.timezone.utc)
        amz_date = now.strftime("%Y%m%dT%H%M%SZ")
        date_stamp = now.strftime("%Y%m%d")
        credential_scope = f"{date_stamp}/{self.region}/{self.service}/aws4_request"

        raw_path = f"/{self.bucket}/{key.lstrip('/')}"
        canonical_uri = _encode_uri_path(raw_path)

        query_params = {
            "X-Amz-Algorithm": "AWS4-HMAC-SHA256",
            "X-Amz-Credential": f"{self.access_key_id}/{credential_scope}",
            "X-Amz-Date": amz_date,
            "X-Amz-Expires": str(expires_in),
            "X-Amz-SignedHeaders": "host",
        }
        if download_filename:
            query_params["response-content-disposition"] = _content_disposition_attachment(download_filename)

        canonical_qs = _canonical_query_string(query_params)
        canonical_headers = f"host:{self.host}\n"
        canonical_request = "\n".join(
            [
                "GET",
                canonical_uri,
                canonical_qs,
                canonical_headers,
                "host",
                "UNSIGNED-PAYLOAD",
            ]
        )

        string_to_sign = "\n".join(
            [
                "AWS4-HMAC-SHA256",
                amz_date,
                credential_scope,
                _sha256_hex(canonical_request.encode("utf-8")),
            ]
        )
        signing_key = _signing_key(self.secret_access_key, date_stamp, self.region, self.service)
        signature = hmac.new(signing_key, string_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()

        return f"https://{self.host}{canonical_uri}?{canonical_qs}&X-Amz-Signature={signature}"

    def set_auto_expire_lifecycle(self, days: int = 1, prefix: str = "s/") -> None:
        """Configure a bucket lifecycle rule so forgotten session files auto-delete after N days."""
        xml_body = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<LifecycleConfiguration xmlns="http://s3.amazonaws.com/doc/2006-03-01/">'
            "<Rule>"
            "<ID>classdrop-auto-expire</ID>"
            f"<Filter><Prefix>{prefix}</Prefix></Filter>"
            "<Status>Enabled</Status>"
            f"<Expiration><Days>{int(days)}</Days></Expiration>"
            "</Rule>"
            "</LifecycleConfiguration>"
        ).encode("utf-8")

        import base64

        content_md5 = base64.b64encode(hashlib.md5(xml_body).digest()).decode("ascii")
        status, _, body = self._request(
            "PUT",
            "",
            query_params={"lifecycle": ""},
            body=xml_body,
            extra_headers={
                "Content-Type": "application/xml",
                "Content-MD5": content_md5,
            },
        )
        if status not in (200, 204):
            raise R2Error(
                f"設定自動過期規則失敗（HTTP {status}）",
                status,
                body.decode("utf-8", errors="replace"),
            )

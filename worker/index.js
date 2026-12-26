/**
 * SOIL Share — Lightweight Cloudflare Worker for R2 streaming & ad-free short URLs.
 *
 * R2 Binding required:
 *   Variable name: BUCKET
 *   R2 bucket:     soil-share-files
 *
 * Routes:
 *   GET /                 -> 302 redirect (no-store) to active session from s/latest.json,
 *                            or calm Chinese idle page if no active share exists
 *   GET /health           -> health text
 *   GET /<id>             -> 302 redirect to /<id>/ (so relative links resolve cleanly)
 *   GET /<id>/            -> R2 object s/<id>/index.html
 *   GET /<id>/<rest...>   -> R2 object s/<id>/<rest...>
 *   GET /s/<id>/<rest...> -> R2 object s/<id>/<rest...> (backward compatibility)
 */

const SESSION_ID_RE = /^[a-z0-9_-]{4,16}$/i;
const LATEST_KEY = "s/latest.json";

function statusPageResponse(status, title, heading, message) {
  const html = `<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>${title} — SOIL Share</title>
  <style>
    body {
      margin: 0;
      min-height: 100vh;
      display: grid;
      place-items: center;
      background: #f6f8f7;
      color: #1c2420;
      font-family: "Noto Sans TC", "Segoe UI", "Microsoft JhengHei", system-ui, sans-serif;
      padding: 24px;
    }
    .card {
      max-width: 440px;
      background: #fff;
      border: 1px solid #e2e6e2;
      border-radius: 14px;
      padding: 32px 36px;
      text-align: center;
    }
    .tag {
      font-size: 11px;
      font-weight: 600;
      letter-spacing: 0.08em;
      color: #0E6135;
      margin-bottom: 10px;
    }
    .tag span { color: #4A3F35; font-weight: 400; }
    h1 { margin: 0 0 10px; font-size: 19px; font-weight: 600; color: #111815; }
    p { margin: 0; font-size: 13.5px; color: #606c66; line-height: 1.65; }
  </style>
</head>
<body>
  <div class="card">
    <div class="tag">SOIL <span>Share</span></div>
    <h1>${heading}</h1>
    <p>${message}</p>
  </div>
</body>
</html>`;
  return new Response(html, {
    status,
    headers: {
      "Content-Type": "text/html; charset=utf-8",
      "Cache-Control": "no-store",
    },
  });
}

function notFoundResponse() {
  return statusPageResponse(
    404,
    "連結已結束",
    "此分享連結已停止或已過期",
    "老師可能已結束本次課堂分享，或檔案已超過 24 小時自動清除。<br />如需教材請向授課老師索取新連結。"
  );
}

function noActiveShareResponse() {
  return statusPageResponse(
    200,
    "目前無進行中分享",
    "目前沒有進行中的課堂分享",
    "請等待老師開始分享教材後，重新整理此頁面即可自動進入。"
  );
}

function redirectNoStore(targetUrl) {
  return new Response(null, {
    status: 302,
    headers: {
      Location: targetUrl,
      "Cache-Control": "no-store",
    },
  });
}

function resolveKey(pathname) {
  let decoded;
  try {
    decoded = decodeURIComponent(pathname);
  } catch {
    return { error: 400 };
  }

  if (decoded.includes("\0") || decoded.includes("\\") || decoded.split("/").includes("..")) {
    return { error: 400 };
  }

  if (decoded === "/health") {
    return { health: true };
  }

  if (decoded === "/") {
    return { root: true };
  }

  if (decoded === "/favicon.ico") {
    return { error: 404 };
  }

  // Backward-compatible /s/<id>/... route
  if (decoded.startsWith("/s/")) {
    const key = decoded.slice(1);
    if (key.endsWith("/")) return { key: key + "index.html" };
    return { key };
  }

  const trimmed = decoded.slice(1);
  const slashIdx = trimmed.indexOf("/");

  // Short URL without trailing slash: /<id> -> redirect to /<id>/
  if (slashIdx === -1) {
    if (SESSION_ID_RE.test(trimmed)) {
      return { redirect: `/${trimmed}/` };
    }
    return { error: 404 };
  }

  const sessionId = trimmed.slice(0, slashIdx);
  const rest = trimmed.slice(slashIdx + 1);
  if (!SESSION_ID_RE.test(sessionId)) {
    return { error: 404 };
  }

  return { key: `s/${sessionId}/${rest || "index.html"}` };
}

function inferContentType(key) {
  const lower = key.toLowerCase();
  if (lower.endsWith(".html")) return "text/html; charset=utf-8";
  if (lower.endsWith(".json")) return "application/json; charset=utf-8";
  if (lower.endsWith(".zip")) return "application/zip";
  if (lower.endsWith(".pdf")) return "application/pdf";
  return "application/octet-stream";
}

export default {
  async fetch(request, env) {
    if (request.method !== "GET" && request.method !== "HEAD") {
      return new Response("Method Not Allowed", { status: 405 });
    }

    const url = new URL(request.url);
    const resolved = resolveKey(url.pathname);

    if (resolved.health) {
      return new Response("SOIL Share Worker is running.", {
        status: 200,
        headers: { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store" },
      });
    }

    if (resolved.root) {
      const latestObj = await env.BUCKET.get(LATEST_KEY);
      if (!latestObj) {
        return noActiveShareResponse();
      }
      try {
        const data = await latestObj.json();
        const sid = typeof data?.session_id === "string" ? data.session_id.trim() : "";
        if (sid && SESSION_ID_RE.test(sid)) {
          return redirectNoStore(new URL(`/${sid}/${url.search}`, url.origin).toString());
        }
      } catch {
        // Fall through to idle page if pointer is malformed
      }
      return noActiveShareResponse();
    }

    if (resolved.redirect) {
      return redirectNoStore(new URL(resolved.redirect + url.search, url.origin).toString());
    }

    if (resolved.error) {
      return resolved.error === 404 ? notFoundResponse() : new Response("Bad Request", { status: 400 });
    }

    const key = resolved.key;
    // Never expose the internal latest pointer directly
    if (key === LATEST_KEY) {
      return notFoundResponse();
    }

    const isDynamic = key.endsWith(".html") || key.endsWith(".json");
    const hasRange = !isDynamic && request.headers.has("range");

    const object =
      request.method === "HEAD"
        ? await env.BUCKET.head(key)
        : await env.BUCKET.get(key, hasRange ? { range: request.headers } : undefined);
    if (!object) {
      return notFoundResponse();
    }

    const headers = new Headers();
    object.writeHttpMetadata(headers);
    if (!headers.has("Content-Type")) {
      headers.set("Content-Type", inferContentType(key));
    }
    if (object.httpEtag) {
      headers.set("ETag", object.httpEtag);
    }
    headers.set("Accept-Ranges", isDynamic ? "none" : "bytes");
    headers.set("Cache-Control", isDynamic ? "no-store" : "private, max-age=300");

    let status = 200;
    if (hasRange && object.range) {
      const start =
        typeof object.range.offset === "number"
          ? object.range.offset
          : Math.max(0, object.size - (object.range.suffix || 0));
      const length =
        typeof object.range.length === "number"
          ? object.range.length
          : object.size - start;
      if (length > 0) {
        status = 206;
        headers.set("Content-Range", `bytes ${start}-${start + length - 1}/${object.size}`);
        headers.set("Content-Length", String(length));
      }
    } else {
      headers.set("Content-Length", String(object.size));
    }

    return new Response(request.method === "HEAD" ? null : object.body, { status, headers });
  },
};

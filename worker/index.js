/**
 * SOIL Share — Lightweight Cloudflare Worker for R2 streaming & ad-free short URLs.
 *
 * R2 Binding required:
 *   Variable name: BUCKET
 *   R2 bucket:     soil-share-files
 *
 * Routes:
 *   GET /                 -> health text
 *   GET /<id>             -> 302 redirect to /<id>/ (so relative links resolve cleanly)
 *   GET /<id>/            -> R2 object s/<id>/index.html
 *   GET /<id>/<rest...>   -> R2 object s/<id>/<rest...>
 *   GET /s/<id>/<rest...> -> R2 object s/<id>/<rest...> (backward compatibility)
 */

const SESSION_ID_RE = /^[a-z0-9_-]{4,16}$/i;

function notFoundResponse() {
  const html = `<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>連結已結束 — SOIL Share</title>
  <style>
    body {
      margin: 0;
      min-height: 100vh;
      display: grid;
      place-items: center;
      background: #f5f9f7;
      color: #15382f;
      font-family: "Noto Sans TC", "Segoe UI", "Microsoft JhengHei", system-ui, sans-serif;
      padding: 24px;
    }
    .card {
      max-width: 440px;
      background: #fff;
      border: 1px solid #d6e2db;
      border-radius: 14px;
      padding: 28px 32px;
      text-align: center;
      box-shadow: 0 2px 8px rgba(28, 67, 50, 0.06);
    }
    h1 { margin: 0 0 10px; font-size: 20px; color: #0E6135; }
    p { margin: 0; font-size: 14px; color: #50635b; line-height: 1.6; }
  </style>
</head>
<body>
  <div class="card">
    <h1>此分享連結已停止或已過期</h1>
    <p>老師可能已結束本次課堂分享，或檔案已超過 24 小時自動清除。<br />如需教材請向授課老師索取新連結。</p>
  </div>
</body>
</html>`;
  return new Response(html, {
    status: 404,
    headers: {
      "Content-Type": "text/html; charset=utf-8",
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

  if (decoded === "/" || decoded === "/health") {
    return { health: true };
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

    if (resolved.redirect) {
      return Response.redirect(new URL(resolved.redirect + url.search, url.origin).toString(), 302);
    }

    if (resolved.error) {
      return resolved.error === 404 ? notFoundResponse() : new Response("Bad Request", { status: 400 });
    }

    const key = resolved.key;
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

// THE GOVERNOR — Cloudflare Worker: serves the site and gives each address its own edition.
//
// GET /seed  ->  {"seed": <uint32>, "visitor": <n or null>}
//   seed    = first 4 bytes of SHA-256(SALT + visitor IP). The raw IP is never stored or returned.
//   visitor = order of first visit (1, 2, 3...) if a KV namespace named VISITS is bound; else null.
// Everything else is served from the static assets folder (index.html, media/...).
//
// Note: "unique IP" is not "unique person" — people behind the same router or VPN share an
// address, and phones change address often. That looseness is part of the piece, but say so.

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === "/seed") {
      const ip = request.headers.get("CF-Connecting-IP") || "0.0.0.0";
      const salt = env.SALT || "governor-default-salt-change-me";
      const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(salt + ip));
      const bytes = new Uint8Array(digest);
      const seed = ((bytes[0] << 24) | (bytes[1] << 16) | (bytes[2] << 8) | bytes[3]) >>> 0;
      const key = [...bytes.slice(0, 12)].map(b => b.toString(16).padStart(2, "0")).join("");

      let visitor = null;
      if (env.VISITS) {
        visitor = await env.VISITS.get("v:" + key);
        if (!visitor) {
          const n = parseInt((await env.VISITS.get("count")) || "0", 10) + 1;   // approximate under heavy concurrency
          await env.VISITS.put("count", String(n));
          await env.VISITS.put("v:" + key, String(n));
          visitor = String(n);
        }
        visitor = parseInt(visitor, 10);
      }
      return new Response(JSON.stringify({ seed, visitor }), {
        headers: { "content-type": "application/json", "cache-control": "no-store" },
      });
    }
    return env.ASSETS.fetch(request);
  },
};

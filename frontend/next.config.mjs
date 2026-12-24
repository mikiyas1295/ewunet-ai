const api = process.env.EWUNET_API_URL || "http://localhost:8000";
const dev = process.env.NODE_ENV !== "production";
// Next.js injects small inline scripts, so 'unsafe-inline' is needed until nonces are added. Everything else is locked to this site.
const csp = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${dev ? " 'unsafe-eval'" : ""}`,
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  "font-src 'self'",
  `connect-src 'self'${dev ? " ws: wss:" : ""}`,
  "frame-ancestors 'none'", "base-uri 'self'", "form-action 'self'", "object-src 'none'",
].join("; ");

export default {
  reactStrictMode: true,
  poweredByHeader: false,
  // Same-origin proxy: the session cookie stays first-party and CORS/Origin checks pass.
  async rewrites() { return [{ source: "/api/v1/:path*", destination: `${api}/api/v1/:path*` }]; },
  async headers() {
    return [{ source: "/(.*)", headers: [
      { key: "Content-Security-Policy", value: csp },
      { key: "X-Content-Type-Options", value: "nosniff" },
      { key: "X-Frame-Options", value: "DENY" },
      { key: "Referrer-Policy", value: "no-referrer" },
      { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
    ] }];
  },
};

// @ts-check
/**
 * Production SSR server (D2, D39). Replaces `react-router-serve` so every
 * response gets security headers and every document a CSP nonce, on Render
 * (no Caddy, D34) as well as behind Caddy (compose.prod).
 *
 * Env: PORT, TRUST_PROXY (hops, "1" behind Caddy or Render), CLIENT_IP_HEADER,
 * CSP_REPORT_ONLY, IMAGE_ORIGINS, GA_MEASUREMENT_ID (adds Google's hosts, D42). See .env.example.
 */
import { createRequestHandler } from "@react-router/express";
import compression from "compression";
import express from "express";
import morgan from "morgan";
import { fileURLToPath } from "node:url";

import {
  analyticsEnabled,
  clientIp,
  contentSecurityPolicy,
  newNonce,
  parseOrigins,
  securityHeaders,
  staticFileHeaders,
} from "./server/security.js";

const here = (/** @type {string} */ path) => fileURLToPath(new URL(path, import.meta.url));
const BUILD = "./build/server/index.js";
const port = Number(process.env.PORT ?? 3000);
const trustProxy = Number(process.env.TRUST_PROXY ?? 0);
const ipHeader = process.env.CLIENT_IP_HEADER || undefined;
const reportOnly = process.env.CSP_REPORT_ONLY === "true";
const imageOrigins = parseOrigins(process.env.IMAGE_ORIGINS);
const analytics = analyticsEnabled(process.env.GA_MEASUREMENT_ID);
const cspHeader = reportOnly ? "Content-Security-Policy-Report-Only" : "Content-Security-Policy";

const app = express();
app.disable("x-powered-by");
if (trustProxy > 0) app.set("trust proxy", trustProxy);

// Plain http only reaches us through a proxy that says so; send it to https (308 keeps the method).
app.use((req, res, next) => {
  if (trustProxy > 0 && req.protocol === "http" && req.path !== "/healthz") {
    res.redirect(308, `https://${req.get("host")}${req.originalUrl}`);
    return;
  }
  const https = req.protocol === "https";
  const nonce = newNonce();
  res.locals.cspNonce = nonce;
  for (const [name, value] of Object.entries(securityHeaders({ https })))
    res.setHeader(name, value);
  res.setHeader(
    cspHeader,
    contentSecurityPolicy({ nonce, imageOrigins, https, reportUri: "/csp-report", analytics }),
  );
  next();
});

app.use(compression());
app.use(
  "/assets",
  express.static(here("./build/client/assets"), { immutable: true, maxAge: "1y" }),
);
app.use(
  express.static(here("./build/client"), {
    maxAge: "1h",
    index: false,
    // sw.js: Cache-Control no-cache, so a deploy replaces the worker at once (D46).
    setHeaders: (res, filePath) => {
      for (const [name, value] of Object.entries(staticFileHeaders(filePath)))
        res.setHeader(name, value);
    },
  }),
);
app.use(morgan("tiny"));

// CSP violation reports land in the server log (report-only rollout, D30). Capped so
// a flood can't fill the log.
let reportsThisMinute = 0;
setInterval(() => (reportsThisMinute = 0), 60_000).unref();
app.post(
  "/csp-report",
  express.json({
    limit: "16kb",
    type: ["application/csp-report", "application/json", "application/reports+json"],
  }),
  (req, res) => {
    if (reportsThisMinute++ < 30)
      console.warn("CSP report", JSON.stringify(req.body).slice(0, 2000));
    res.status(204).end();
  },
);

const build = await import(BUILD);
app.all(
  "*",
  createRequestHandler({
    build,
    mode: process.env.NODE_ENV,
    getLoadContext: (req, res) => ({
      cspNonce: String(res.locals.cspNonce),
      clientIp: clientIp(req, ipHeader),
    }),
  }),
);

const server = app.listen(port, () => console.log(`SSR server on http://localhost:${port}`));
for (const signal of ["SIGTERM", "SIGINT"]) process.once(signal, () => server.close());

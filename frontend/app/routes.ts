import { index, layout, prefix, route, type RouteConfig } from "@react-router/dev/routes";

// Indonesian slugs (requirements §3). Routes are added per milestone.
// No /daftar or /lupa-password: login is email + code only (R20, D21).
export default [
  layout("routes/shop-layout.tsx", [
    index("routes/home.tsx"),
    route("keranjang", "routes/cart.tsx"),
    route("masuk", "routes/login.tsx"),
    route("akun", "routes/account.tsx"),
    route("*", "routes/not-found.tsx"),
  ]),
  // Admin (client-rendered, D2). Its own layout and neutral theme (D31).
  ...prefix("admin", [
    layout("routes/admin/layout.tsx", [
      index("routes/admin/home.tsx"),
      route("branding", "routes/admin/branding.tsx"),
    ]),
  ]),
  route("manifest.webmanifest", "routes/manifest.ts"),
] satisfies RouteConfig;

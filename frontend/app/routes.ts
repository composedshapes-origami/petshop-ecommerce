import { index, route, type RouteConfig } from "@react-router/dev/routes";

// Indonesian slugs (requirements §3). Routes are added per milestone.
// No /daftar or /lupa-password: login is email + code only (R20, D21).
export default [
  index("routes/home.tsx"),
  route("keranjang", "routes/cart.tsx"),
  route("masuk", "routes/login.tsx"),
  route("akun", "routes/account.tsx"),
  route("*", "routes/not-found.tsx"),
] satisfies RouteConfig;

import { index, route, type RouteConfig } from "@react-router/dev/routes";

// Indonesian slugs (requirements §3). Routes are added per milestone.
export default [
  index("routes/home.tsx"),
  route("keranjang", "routes/cart.tsx"),
  route("*", "routes/not-found.tsx"),
] satisfies RouteConfig;

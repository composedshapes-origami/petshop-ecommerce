import { index, layout, prefix, route, type RouteConfig } from "@react-router/dev/routes";

// Indonesian slugs (requirements §3). Routes are added per milestone.
// No /daftar or /lupa-password: login is email + code only (R20, D21).
export default [
  layout("routes/shop-layout.tsx", [
    index("routes/home.tsx"),
    route("shop", "routes/shop.tsx", { id: "shop" }),
    route("anjing", "routes/shop.tsx", { id: "shop-dog" }),
    route("kucing", "routes/shop.tsx", { id: "shop-cat" }),
    route("produk/:slug", "routes/product.tsx"),
    route("keranjang", "routes/cart.tsx"),
    route("masuk", "routes/login.tsx"),
    route("akun", "routes/account.tsx"),
    route("*", "routes/not-found.tsx"),
  ]),
  // Admin (client-rendered, D2). Its own layout and neutral theme (D31).
  // Outside the admin layout, which sends logged-out staff here (D25).
  route("admin/masuk", "routes/admin/login.tsx"),
  ...prefix("admin", [
    layout("routes/admin/layout.tsx", [
      index("routes/admin/home.tsx"),
      route("branding", "routes/admin/branding.tsx"),
      route("products", "routes/admin/catalog/products.tsx"),
      route("products/new", "routes/admin/catalog/product-edit.tsx", { id: "admin-product-new" }),
      route("products/:productId", "routes/admin/catalog/product-edit.tsx"),
      route("categories", "routes/admin/catalog/categories.tsx"),
      route("inventory", "routes/admin/catalog/inventory.tsx"),
      route("orders", "routes/admin/sales/orders.tsx"),
      route("orders/:orderId", "routes/admin/sales/order-detail.tsx"),
      route("payments", "routes/admin/sales/payments.tsx"),
      route("payments/:paymentId", "routes/admin/sales/payment-detail.tsx"),
      route("customers", "routes/admin/sales/customers.tsx"),
      route("customers/:userId", "routes/admin/sales/customer-detail.tsx"),
      route("vouchers", "routes/admin/sales/vouchers.tsx"),
      route("vouchers/new", "routes/admin/sales/voucher-edit.tsx", { id: "admin-voucher-new" }),
      route("vouchers/:voucherId", "routes/admin/sales/voucher-edit.tsx"),
      route("reports/sales", "routes/admin/reports/sales.tsx"),
      route("reports/best-sellers", "routes/admin/reports/best-sellers.tsx"),
      route("content/banners", "routes/admin/content/banners.tsx"),
      route("content/blog", "routes/admin/content/blog.tsx"),
      route("content/blog/new", "routes/admin/content/post-edit.tsx", { id: "admin-post-new" }),
      route("content/blog/:postId", "routes/admin/content/post-edit.tsx"),
      route("content/faq", "routes/admin/content/faq.tsx"),
      route("content/pages", "routes/admin/content/pages.tsx"),
      route("content/settings", "routes/admin/content/settings.tsx"),
      route("menus", "routes/admin/access/menus.tsx", { id: "admin-menus-index" }),
      route("menus/:menuKey", "routes/admin/access/menus.tsx"),
      route("roles", "routes/admin/access/roles.tsx"),
      route("roles/:roleId/access", "routes/admin/access/role-access.tsx"),
      route("permissions", "routes/admin/access/roles.tsx", { id: "admin-permissions" }),
      route("users", "routes/admin/access/users.tsx"),
      route("activity", "routes/admin/access/activity.tsx"),
    ]),
  ]),
  route("manifest.webmanifest", "routes/manifest.ts"),
  route("healthz", "routes/healthz.ts"),
  route("api/*", "routes/api-proxy.ts"),
] satisfies RouteConfig;

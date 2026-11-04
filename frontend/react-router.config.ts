import type { Config } from "@react-router/dev/config";

// D2: framework mode with SSR. Public storefront routes render on the server;
// cart, checkout, account and /admin routes fetch on the client only.
export default {
  appDirectory: "app",
  ssr: true,
} satisfies Config;

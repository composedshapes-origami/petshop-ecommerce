import { createContext, useContext } from "react";

/**
 * The CSP nonce for this document (D30, D39). Set by entry.server.tsx; empty in
 * the browser, where browsers hide nonces from scripts anyway.
 */
const NonceContext = createContext<string | undefined>(undefined);

export const NonceProvider = NonceContext.Provider;

export function useNonce(): string | undefined {
  return useContext(NonceContext);
}

declare module "react-router" {
  interface AppLoadContext {
    /** From server.js; undefined under `react-router dev`. */
    cspNonce?: string;
    /** The browser's IP as server.js trusts it (D39); forwarded by the /api proxy. */
    clientIp?: string;
  }
}

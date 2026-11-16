// Types for server/security.js, so TypeScript tests can import it.
export const MIDTRANS_ORIGINS: string[];
export function newNonce(): string;
export function parseOrigins(raw: string | undefined): string[];
export function contentSecurityPolicy(options: {
  nonce: string;
  imageOrigins?: string[];
  https?: boolean;
  reportUri?: string;
}): string;
export function securityHeaders(options: { https: boolean }): Record<string, string>;
export function clientIp(
  req: { headers: Record<string, string | string[] | undefined>; ip?: string },
  header: string | undefined,
): string | undefined;

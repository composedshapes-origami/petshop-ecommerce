// Types for server/security.js, so TypeScript tests can import it.
export const MIDTRANS_ORIGINS: string[];
export const GA_SCRIPT_ORIGINS: string[];
export const GA_CONNECT_ORIGINS: string[];
export const GA_IMAGE_ORIGINS: string[];
export function analyticsEnabled(raw: string | undefined): boolean;
export function newNonce(): string;
export function parseOrigins(raw: string | undefined): string[];
export function contentSecurityPolicy(options: {
  nonce: string;
  imageOrigins?: string[];
  https?: boolean;
  reportUri?: string;
  analytics?: boolean;
}): string;
export function securityHeaders(options: { https: boolean }): Record<string, string>;
export const SERVICE_WORKER_FILE: string;
export function staticFileHeaders(filePath: string): Record<string, string>;
export function clientIp(
  req: { headers: Record<string, string | string[] | undefined>; ip?: string },
  header: string | undefined,
): string | undefined;

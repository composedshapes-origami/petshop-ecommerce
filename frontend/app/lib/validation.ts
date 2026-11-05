/** Field checks for every form (N9). They return the message to show, or undefined when fine. */
import { t } from "~/i18n/id";

const m = t.validation;

/** N9's exact rule. The backend still validates every email itself. */
export const EMAIL_PATTERN = /^[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$/;

export const isValidEmail = (value: string): boolean => EMAIL_PATTERN.test(value);

/** Keys are the API's field paths, such as `name` or `variants.0.sku`. */
export type FieldErrors = Record<string, string | undefined>;

export const hasErrors = (errors: FieldErrors): boolean => Object.values(errors).some(Boolean);

export function textError(
  value: string | null | undefined,
  label: string,
  rules: {
    required?: boolean;
    min?: number;
    max?: number;
    pattern?: RegExp;
    patternMessage?: string;
  } = {},
): string | undefined {
  const text = (value ?? "").trim();
  if (!text) return rules.required ? m.required(label) : undefined;
  if (rules.min !== undefined && text.length < rules.min) return m.minLength(label, rules.min);
  if (rules.max !== undefined && text.length > rules.max) return m.maxLength(label, rules.max);
  if (rules.pattern && !rules.pattern.test(text)) return rules.patternMessage ?? m.format(label);
  return undefined;
}

/** Trims first, so callers must send the trimmed value too. */
export function emailError(
  value: string | null | undefined,
  label: string,
  rules: { required?: boolean } = {},
): string | undefined {
  const text = (value ?? "").trim();
  if (!text) return rules.required ? m.required(label) : undefined;
  return isValidEmail(text) ? undefined : m.email(label);
}

export function numberError(
  value: number | null | undefined,
  label: string,
  rules: { required?: boolean; min?: number; max?: number } = {},
): string | undefined {
  if (value === null || value === undefined) return rules.required ? m.required(label) : undefined;
  if (!Number.isInteger(value)) return m.wholeNumber(label);
  if (rules.min !== undefined && value < rules.min) return m.min(label, rules.min);
  if (rules.max !== undefined && value > rules.max) return m.max(label, rules.max);
  return undefined;
}

/** Same rule as the backend's SafeUrl (D30): a /path, or http(s), mailto and tel links. */
export function isSafeUrl(value: string): boolean {
  const url = value.trim();
  if (url.startsWith("/") && !url.startsWith("//")) return true;
  return /^(https?:\/\/|mailto:|tel:)/i.test(url) && !/[\n ]/.test(url);
}

export function urlError(value: string | null | undefined, label: string): string | undefined {
  const url = (value ?? "").trim();
  if (!url) return undefined;
  if (url.length > 300) return m.maxLength(label, 300);
  return isSafeUrl(url) ? undefined : m.url(label);
}

/** Puts the API's validation and conflict errors onto the form field they belong to (N9). */
import { apiErrorCode, apiErrorDetails, isHttpResponse } from "~/api/client";
import type { ErrorResponse } from "~/api/generated/api";
import { t } from "~/i18n/id";

import type { FieldErrors } from "./validation";

const m = t.validation;

export interface ApiFieldMap {
  /** API field path to its label. Use `*` for array indexes: `variants.*.sku`. */
  labels: Record<string, string>;
  /** Error code to the field it belongs to, or a function that reads the field from `details`. */
  codes?: Record<string, string | ((details: Record<string, unknown>) => string[])>;
}

/** Errors a form shows under a field, so its mutation shouldn't toast them as well. */
const FIELD_ERROR_CODES = new Set([
  "VALIDATION_ERROR",
  "SLUG_TAKEN",
  "SKU_TAKEN",
  "CODE_TAKEN",
  "STAFF_EXISTS",
  "ROLE_EXISTS",
  "INVALID_PARENT",
  "CATEGORY_TOO_DEEP",
  "WARRANTY_EXCEEDS_RETENTION",
  "RETENTION_BELOW_WARRANTY",
]);

export function isFieldError(err: unknown): boolean {
  const code = apiErrorCode(err);
  return code !== null && FIELD_ERROR_CODES.has(code);
}

/** Pydantic's text is English and the error handler drops its limits, so go by type only. */
function messageFor(type: string | undefined, label: string): string {
  switch (type) {
    case "missing":
      return m.required(label);
    case "string_too_short":
    case "too_short":
      return m.tooShort(label);
    case "string_too_long":
    case "too_long":
      return m.tooLong(label);
    case "string_pattern_mismatch":
      return m.format(label);
    case "greater_than":
    case "greater_than_equal":
    case "less_than":
    case "less_than_equal":
      return m.outOfRange(label);
    case "int_parsing":
    case "int_from_float":
    case "int_type":
      return m.wholeNumber(label);
    default:
      return m.invalid(label);
  }
}

/** The nearest mapped field for a path, so `tags.3` lands on `tags`. */
function findField(path: string[], labels: ApiFieldMap["labels"]) {
  for (let n = path.length; n > 0; n--) {
    const part = path.slice(0, n);
    const label = labels[part.map((p) => (/^\d+$/.test(p) ? "*" : p)).join(".")];
    if (label) return { key: part.join("."), label };
  }
  return null;
}

/**
 * `complete` is false when part of the error has no field to go to, such as a rule
 * across several fields, so the form still has to tell the user some other way.
 */
export function mapApiErrors(
  err: unknown,
  map: ApiFieldMap,
): { fields: FieldErrors; complete: boolean } {
  const fields: FieldErrors = {};
  if (!isHttpResponse<unknown, ErrorResponse>(err)) return { fields, complete: false };
  const code = apiErrorCode(err);

  if (code === "VALIDATION_ERROR") {
    const errors = (apiErrorDetails(err).errors ?? []) as {
      type?: string;
      loc?: (string | number)[];
    }[];
    let complete = errors.length > 0;
    for (const e of errors) {
      const [where, ...rest] = e.loc ?? [];
      const found = where === "body" ? findField(rest.map(String), map.labels) : null;
      if (!found) complete = false;
      else fields[found.key] ??= messageFor(e.type, found.label);
    }
    return { fields, complete };
  }

  const target = code ? map.codes?.[code] : undefined;
  if (!target) return { fields, complete: false };
  const keys = typeof target === "string" ? [target] : target(apiErrorDetails(err));
  const message = err.error?.error?.message ?? t.auth.errors.generic;
  for (const key of keys) fields[key] = message;
  return { fields, complete: keys.length > 0 };
}

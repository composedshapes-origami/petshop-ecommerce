import { useCallback, useMemo } from "react";
import { useSearchParams } from "react-router";

type Value = string | number | boolean | null | undefined;

/**
 * List filters live in the URL (CLAUDE.md admin rule), so a reload or a shared
 * link keeps them. Empty values are dropped so the API never gets "null".
 */
export function useUrlFilters<T extends Record<string, Value>>(defaults: T) {
  const [params, setParams] = useSearchParams();

  const values = useMemo(() => {
    const out: Record<string, Value> = { ...defaults };
    for (const [key, def] of Object.entries(defaults)) {
      const raw = params.get(key);
      if (raw === null) continue;
      if (typeof def === "number") out[key] = Number(raw) || def;
      else if (typeof def === "boolean") out[key] = raw === "true";
      else out[key] = raw;
    }
    for (const [key, raw] of params.entries()) if (!(key in out)) out[key] = raw;
    return out as T;
  }, [params, defaults]);

  const set = useCallback(
    (patch: Partial<Record<keyof T, Value>>, opts: { keepPage?: boolean } = {}) => {
      setParams(
        (prev) => {
          const next = new URLSearchParams(prev);
          for (const [k, v] of Object.entries(patch)) {
            if (v === null || v === undefined || v === "" || v === defaults[k]) next.delete(k);
            else next.set(k, String(v));
          }
          if (!opts.keepPage && !("page" in patch)) next.delete("page");
          return next;
        },
        { replace: true },
      );
    },
    [setParams, defaults],
  );

  return [values, set] as const;
}

/** `{ a: "", b: null, c: 1 }` → `{ c: 1 }` for the generated client. */
export function clean<T extends object>(query: T): Partial<T> {
  const out: Partial<T> = {};
  for (const [k, v] of Object.entries(query as Record<string, unknown>)) {
    if (v !== null && v !== undefined && v !== "") (out as Record<string, unknown>)[k] = v;
  }
  return out;
}

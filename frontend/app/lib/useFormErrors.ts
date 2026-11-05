import { useState } from "react";

import { errorMessage } from "~/api/queries/admin/common";
import { toast } from "~/stores/toast";

import { isFieldError, mapApiErrors, type ApiFieldMap } from "./apiFieldErrors";
import { hasErrors, type FieldErrors } from "./validation";

/** Scrolls to the first error on screen and focuses its input. */
function revealFirstError() {
  requestAnimationFrame(() => {
    const el = document.querySelector<HTMLElement>("[data-field-error]");
    if (!el) return;
    el.scrollIntoView({ block: "center" });
    const control = el.dataset.control;
    if (control) document.getElementById(control)?.focus({ preventScroll: true });
  });
}

/**
 * The state behind N9's errors, for forms on the admin kit.
 *
 * Nothing shows until the first failed submit. After that the rules re-run as the user types, so
 * a message goes away as soon as the field is fixed. Errors from the API stay until `form` changes.
 *
 * @param client what the form's rules say about its current values
 * @param form the current values, or null while a modal form is closed (which clears everything)
 */
export function useFormErrors(client: FieldErrors, form: unknown, api?: ApiFieldMap) {
  const snapshot = JSON.stringify(form ?? null);
  const [attempted, setAttempted] = useState(false);
  const [server, setServer] = useState<{ at: string; fields: FieldErrors } | null>(null);

  if ((form === null || form === undefined) && (attempted || server)) {
    setAttempted(false);
    setServer(null);
  }

  const fromServer = server?.at === snapshot ? server.fields : {};
  const of = (key: string) => (attempted ? client[key] : undefined) ?? fromServer[key];

  /** False, and shows the errors, when the form can't be sent yet. */
  const check = (): boolean => {
    if (!hasErrors(client)) return true;
    setAttempted(true);
    revealFirstError();
    return false;
  };

  /** True when at least one error landed on a field. */
  const applyApi = (err: unknown): boolean => {
    const { fields } = api ? mapApiErrors(err, api) : { fields: {} };
    setServer({ at: snapshot, fields });
    if (!hasErrors(fields)) return false;
    revealFirstError();
    return true;
  };

  /** Checks the rules, runs `send`, and puts what the API rejects onto its fields. */
  const submit = async (send: () => Promise<unknown>): Promise<void> => {
    if (!check()) return;
    setServer(null);
    try {
      await send();
    } catch (err) {
      applyApi(err);
      const complete = api ? mapApiErrors(err, api).complete : false;
      // Hooks flagged `fieldErrors` leave these to the form; anything else they've toasted already.
      if (isFieldError(err) && !complete) toast.error(errorMessage(err));
    }
  };

  return { of, check, applyApi, submit };
}

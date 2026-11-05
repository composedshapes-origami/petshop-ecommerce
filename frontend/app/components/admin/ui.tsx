/**
 * Admin UI kit. Neutral zinc palette, independent of the store brand (D31).
 * Desktop first, usable on a phone: tables scroll sideways in their own box.
 */
import * as Dialog from "@radix-ui/react-dialog";
import {
  createContext,
  forwardRef,
  useContext,
  useId,
  useState,
  type ButtonHTMLAttributes,
  type InputHTMLAttributes,
  type ReactNode,
  type SelectHTMLAttributes,
  type TextareaHTMLAttributes,
} from "react";
import { Link } from "react-router";

import { RequiredMark } from "~/components/ui/RequiredMark";
import { ta } from "~/i18n/admin";
import { useToasts } from "~/stores/toast";

export const cx = (...parts: (string | false | null | undefined)[]) =>
  parts.filter(Boolean).join(" ");

// ---------------------------------------------------------------- layout

export function PageHeader({
  title,
  lead,
  actions,
  back,
}: {
  title: string;
  lead?: ReactNode;
  actions?: ReactNode;
  back?: { to: string; label: string };
}) {
  return (
    <div className="mb-6 flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
      <div>
        {back ? (
          <Link to={back.to} className="text-sm text-zinc-500 hover:text-zinc-800">
            ← {back.label}
          </Link>
        ) : null}
        <h1 className="text-2xl font-semibold text-zinc-900">{title}</h1>
        {lead ? <p className="mt-1 text-sm text-zinc-600">{lead}</p> : null}
      </div>
      {actions ? <div className="flex flex-wrap gap-2">{actions}</div> : null}
    </div>
  );
}

export function Panel({
  title,
  actions,
  children,
  className,
}: {
  title?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={cx("rounded-lg border border-zinc-200 bg-white p-4 md:p-5", className)}>
      {title || actions ? (
        <div className="mb-4 flex items-center justify-between gap-3">
          {title ? <h2 className="font-semibold text-zinc-900">{title}</h2> : <span />}
          {actions}
        </div>
      ) : null}
      {children}
    </section>
  );
}

export function Stat({
  label,
  value,
  hint,
}: {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
}) {
  return (
    <div className="rounded-lg border border-zinc-200 bg-white p-4">
      <p className="text-sm text-zinc-500">{label}</p>
      <p className="mt-1 text-2xl font-semibold text-zinc-900 tabular-nums">{value}</p>
      {hint ? <p className="mt-1 text-xs text-zinc-500">{hint}</p> : null}
    </div>
  );
}

// ---------------------------------------------------------------- controls

type ButtonVariant = "primary" | "secondary" | "danger" | "ghost";
const buttonCls: Record<ButtonVariant, string> = {
  primary: "bg-zinc-900 text-white hover:bg-zinc-700",
  secondary: "border border-zinc-300 bg-white text-zinc-800 hover:bg-zinc-100",
  danger: "bg-red-700 text-white hover:bg-red-600",
  ghost: "text-zinc-700 hover:bg-zinc-100",
};

export const Button = forwardRef<
  HTMLButtonElement,
  ButtonHTMLAttributes<HTMLButtonElement> & {
    variant?: ButtonVariant;
    busy?: boolean;
    size?: "sm" | "md";
  }
>(function Button(
  { variant = "secondary", busy, size = "md", className, children, disabled, ...rest },
  ref,
) {
  return (
    <button
      ref={ref}
      type="button"
      disabled={disabled || busy}
      className={cx(
        "inline-flex items-center justify-center gap-2 rounded-md font-medium whitespace-nowrap",
        "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-zinc-900",
        "disabled:cursor-not-allowed disabled:opacity-40",
        size === "sm" ? "px-2.5 py-1 text-xs" : "px-4 py-2 text-sm",
        buttonCls[variant],
        className,
      )}
      {...rest}
    >
      {busy ? (
        <span
          aria-hidden
          className="size-3 animate-spin rounded-full border-2 border-current border-t-transparent"
        />
      ) : null}
      {children}
    </button>
  );
});

export function ButtonLink({
  to,
  children,
  variant = "secondary",
}: {
  to: string;
  children: ReactNode;
  variant?: ButtonVariant;
}) {
  return (
    <Link
      to={to}
      className={cx(
        "inline-flex items-center justify-center rounded-md px-4 py-2 text-sm font-medium",
        buttonCls[variant],
      )}
    >
      {children}
    </Link>
  );
}

const fieldCls =
  "block w-full rounded-md border border-zinc-300 bg-white px-3 py-2 text-sm text-zinc-900 " +
  "focus-visible:outline-2 focus-visible:outline-zinc-900 aria-invalid:border-red-600 disabled:bg-zinc-100";

/** Lets a control inside <Field> mark itself invalid or required without extra props. */
const FieldContext = createContext<{
  invalid: boolean;
  required: boolean;
  describedBy?: string;
} | null>(null);

export const useFieldContext = () => useContext(FieldContext);

function useFieldAria() {
  const field = useFieldContext();
  if (!field) return {};
  return {
    "aria-invalid": field.invalid || undefined,
    "aria-required": field.required || undefined,
    "aria-describedby": field.describedBy,
  };
}

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(
  function Input({ className, ...rest }, ref) {
    const aria = useFieldAria();
    return <input ref={ref} className={cx(fieldCls, className)} {...aria} {...rest} />;
  },
);

export function Textarea({ className, ...rest }: TextareaHTMLAttributes<HTMLTextAreaElement>) {
  const aria = useFieldAria();
  return <textarea className={cx(fieldCls, "min-h-24", className)} {...aria} {...rest} />;
}

export function Select({ className, children, ...rest }: SelectHTMLAttributes<HTMLSelectElement>) {
  const aria = useFieldAria();
  return (
    <select className={cx(fieldCls, className)} {...aria} {...rest}>
      {children}
    </select>
  );
}

/** N9: the message directly under an input. `control` is the id to focus on a failed submit. */
export function FieldError({
  text,
  id,
  control,
}: {
  text?: string | null;
  id?: string;
  control?: string;
}) {
  if (!text) return null;
  return (
    <p id={id} data-field-error data-control={control} className="mt-1 text-xs text-red-700">
      {text}
    </p>
  );
}

export function Field({
  label,
  required = false,
  hint,
  error,
  children,
  className,
}: {
  label: string;
  required?: boolean;
  hint?: ReactNode;
  error?: string | null;
  children: (id: string) => ReactNode;
  className?: string;
}) {
  const id = useId();
  const noteId = `${id}-note`;
  return (
    <div className={cx("mb-4 last:mb-0", className)}>
      <label htmlFor={id} className="mb-1 block text-sm font-medium text-zinc-800">
        {label}
        {required ? <RequiredMark /> : null}
      </label>
      <FieldContext.Provider
        value={{
          invalid: !!error,
          required,
          describedBy: error || hint ? noteId : undefined,
        }}
      >
        {children(id)}
      </FieldContext.Provider>
      {error ? (
        <FieldError id={noteId} text={error} control={id} />
      ) : hint ? (
        <p id={noteId} className="mt-1 text-xs text-zinc-500">
          {hint}
        </p>
      ) : null}
    </div>
  );
}

export function Checkbox({
  label,
  checked,
  onChange,
  disabled,
}: {
  label: ReactNode;
  checked: boolean;
  onChange: (v: boolean) => void;
  disabled?: boolean;
}) {
  return (
    <label className="inline-flex items-center gap-2 text-sm text-zinc-800">
      <input
        type="checkbox"
        className="size-4 rounded border-zinc-300"
        checked={checked}
        disabled={disabled}
        onChange={(e) => onChange(e.target.checked)}
      />
      {label}
    </label>
  );
}

/** Rupiah amount input: digits only, shown with dots (D16). */
export function MoneyInput({
  value,
  onChange,
  id,
  allowEmpty,
  ...rest
}: {
  value: number | null;
  onChange: (v: number | null) => void;
  id?: string;
  allowEmpty?: boolean;
} & Omit<InputHTMLAttributes<HTMLInputElement>, "value" | "onChange">) {
  return (
    <div className="relative">
      <span className="pointer-events-none absolute inset-y-0 left-3 flex items-center text-sm text-zinc-500">
        Rp
      </span>
      <Input
        id={id}
        inputMode="numeric"
        className="pl-10 tabular-nums"
        value={value == null ? "" : new Intl.NumberFormat("id-ID").format(value)}
        onChange={(e) => {
          const digits = e.target.value.replace(/\D/g, "");
          onChange(digits === "" ? (allowEmpty ? null : 0) : Number(digits));
        }}
        {...rest}
      />
    </div>
  );
}

// ---------------------------------------------------------------- feedback

const badgeTone = {
  zinc: "bg-zinc-100 text-zinc-700",
  green: "bg-emerald-100 text-emerald-900",
  yellow: "bg-amber-100 text-amber-900",
  red: "bg-red-100 text-red-900",
  blue: "bg-sky-100 text-sky-900",
} as const;

export function Badge({
  tone = "zinc",
  children,
}: {
  tone?: keyof typeof badgeTone;
  children: ReactNode;
}) {
  return (
    <span
      className={cx(
        "inline-flex rounded px-2 py-0.5 text-xs font-medium whitespace-nowrap",
        badgeTone[tone],
      )}
    >
      {children}
    </span>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="py-10 text-center text-sm text-zinc-500">{children}</p>;
}

export function Loading() {
  return <p className="py-10 text-center text-sm text-zinc-500">{ta.loading}</p>;
}

export function ErrorNote({ text }: { text: string }) {
  return (
    <p role="alert" className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-800">
      {text}
    </p>
  );
}

export function Toasts() {
  const toasts = useToasts((s) => s.toasts);
  const dismiss = useToasts((s) => s.dismiss);
  return (
    <div className="pointer-events-none fixed inset-x-0 bottom-4 z-50 flex flex-col items-center gap-2 px-4">
      {toasts.map((t) => (
        <button
          key={t.id}
          type="button"
          role={t.kind === "error" ? "alert" : "status"}
          onClick={() => dismiss(t.id)}
          className={cx(
            "pointer-events-auto max-w-md rounded-md px-4 py-3 text-left text-sm shadow-lg",
            t.kind === "error" ? "bg-red-700 text-white" : "bg-zinc-900 text-white",
          )}
        >
          {t.text}
        </button>
      ))}
    </div>
  );
}

// ---------------------------------------------------------------- table + pager

export interface Column<T> {
  key: string;
  header: ReactNode;
  cell: (row: T) => ReactNode;
  className?: string;
  align?: "right";
}

export function DataTable<T>({
  rows,
  columns,
  rowKey,
  empty = ta.empty,
  onRowClick,
}: {
  rows: T[];
  columns: Column<T>[];
  rowKey: (row: T) => string;
  empty?: ReactNode;
  onRowClick?: (row: T) => void;
}) {
  if (rows.length === 0) return <Empty>{empty}</Empty>;
  return (
    <div className="-mx-4 overflow-x-auto md:mx-0">
      <table className="min-w-full text-sm">
        <thead>
          <tr className="border-b border-zinc-200 text-left text-xs tracking-wide text-zinc-500 uppercase">
            {columns.map((c) => (
              <th
                key={c.key}
                className={cx(
                  "px-4 py-2 font-medium whitespace-nowrap md:px-3",
                  c.align === "right" && "text-right",
                  c.className,
                )}
              >
                {c.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr
              key={rowKey(row)}
              className={cx(
                "border-b border-zinc-100 last:border-0",
                onRowClick && "cursor-pointer hover:bg-zinc-50",
              )}
              onClick={onRowClick ? () => onRowClick(row) : undefined}
            >
              {columns.map((c) => (
                <td
                  key={c.key}
                  className={cx(
                    "px-4 py-2.5 align-top md:px-3",
                    c.align === "right" && "text-right tabular-nums",
                    c.className,
                  )}
                >
                  {c.cell(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Pager({
  page,
  pageSize,
  total,
  onPage,
}: {
  page: number;
  pageSize: number;
  total: number;
  onPage: (p: number) => void;
}) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  if (total <= pageSize) return <p className="mt-3 text-xs text-zinc-500">{ta.rows(total)}</p>;
  return (
    <div className="mt-3 flex items-center justify-between gap-3 text-sm">
      <span className="text-xs text-zinc-500">{ta.rows(total)}</span>
      <div className="flex items-center gap-2">
        <Button size="sm" disabled={page <= 1} onClick={() => onPage(page - 1)}>
          ← {ta.prev}
        </Button>
        <span className="text-xs text-zinc-600 tabular-nums">
          {page} / {pages}
        </span>
        <Button size="sm" disabled={page >= pages} onClick={() => onPage(page + 1)}>
          {ta.next} →
        </Button>
      </div>
    </div>
  );
}

export function Toolbar({ children }: { children: ReactNode }) {
  return (
    <div className="mb-4 flex flex-col gap-2 md:flex-row md:flex-wrap md:items-end">{children}</div>
  );
}

/** Search box that commits on Enter or blur (keeps typing smooth, URL updates once). */
export function SearchBox({
  value,
  onSearch,
  placeholder,
}: {
  value: string;
  onSearch: (q: string) => void;
  placeholder?: string;
}) {
  const [text, setText] = useState(value);
  const [synced, setSynced] = useState(value);
  if (value !== synced) {
    setSynced(value);
    setText(value);
  }
  return (
    <Input
      type="search"
      className="md:w-72"
      placeholder={placeholder ?? ta.search}
      value={text}
      aria-label={placeholder ?? ta.search}
      onChange={(e) => setText(e.target.value)}
      onKeyDown={(e) => {
        if (e.key === "Enter") onSearch(text.trim());
      }}
      onBlur={() => text.trim() !== value && onSearch(text.trim())}
    />
  );
}

// ---------------------------------------------------------------- dialogs

export function Modal({
  open,
  onOpenChange,
  title,
  children,
  footer,
  wide,
}: {
  open: boolean;
  onOpenChange: (v: boolean) => void;
  title: string;
  children: ReactNode;
  footer?: ReactNode;
  wide?: boolean;
}) {
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-40 bg-black/40" />
        <Dialog.Content
          className={cx(
            "font-admin fixed inset-x-4 top-[8vh] z-50 mx-auto max-h-[84vh] overflow-y-auto rounded-lg bg-white p-5 shadow-xl",
            wide ? "max-w-3xl" : "max-w-lg",
          )}
        >
          <Dialog.Title className="mb-4 text-lg font-semibold text-zinc-900">{title}</Dialog.Title>
          <Dialog.Description className="sr-only">{title}</Dialog.Description>
          {children}
          {footer ? <div className="mt-5 flex flex-wrap justify-end gap-2">{footer}</div> : null}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

export function ConfirmButton({
  label,
  title,
  body,
  confirmLabel,
  onConfirm,
  variant = "danger",
  disabled,
  size,
}: {
  label: ReactNode;
  title: string;
  body: ReactNode;
  confirmLabel: string;
  onConfirm: () => Promise<unknown>;
  variant?: ButtonVariant;
  disabled?: boolean;
  size?: "sm" | "md";
}) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  return (
    <>
      <Button
        variant={variant === "danger" ? "secondary" : variant}
        size={size}
        disabled={disabled}
        onClick={() => setOpen(true)}
      >
        {label}
      </Button>
      <Modal
        open={open}
        onOpenChange={setOpen}
        title={title}
        footer={
          <>
            <Button onClick={() => setOpen(false)}>{ta.cancel}</Button>
            <Button
              variant={variant}
              busy={busy}
              onClick={async () => {
                setBusy(true);
                try {
                  await onConfirm();
                  setOpen(false);
                } finally {
                  setBusy(false);
                }
              }}
            >
              {confirmLabel}
            </Button>
          </>
        }
      >
        <div className="text-sm text-zinc-700">{body}</div>
      </Modal>
    </>
  );
}

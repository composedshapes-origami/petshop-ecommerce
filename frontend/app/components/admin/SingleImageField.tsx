import { useRef, useState } from "react";

import type { BodyAdminMediaCreate, MediaRead } from "~/api/generated/api";
import { useUploadMedia } from "~/api/queries/admin/catalog";
import { errorMessage } from "~/api/queries/admin/common";
import { ta } from "~/i18n/admin";

import { fileError } from "./ImageManager";
import { Button, FieldError } from "./ui";

export interface SingleImageLabels {
  empty: string;
  upload: string;
  replace: string;
  remove: string;
  uploading: string;
}

/**
 * Upload, replace or remove one image held by ID (brand logos, the Beranda hero).
 * The upload only creates the `media` row; the page saves the ID with its own form.
 */
export function SingleImageField({
  id,
  label,
  hint,
  purpose,
  labels,
  background = "#ffffff",
  image,
  onChange,
  disabled,
}: {
  id: string;
  label: string;
  hint: string;
  purpose: BodyAdminMediaCreate["purpose"];
  labels: SingleImageLabels;
  /** The colour the image sits on in the shop, so staff can judge it. */
  background?: string;
  image: MediaRead | null;
  onChange: (image: MediaRead | null) => void;
  disabled?: boolean;
}) {
  const upload = useUploadMedia();
  const input = useRef<HTMLInputElement>(null);
  const [error, setError] = useState<string | null>(null);

  const onFile = async (file: File | undefined) => {
    if (input.current) input.current.value = "";
    if (!file) return;
    const rejected = fileError(file);
    setError(rejected);
    if (rejected) return;
    try {
      onChange(await upload.mutateAsync({ file, purpose, alt: "" }));
    } catch (err) {
      setError(ta.rules.uploadFailed(file.name, errorMessage(err)));
    }
  };

  return (
    <div data-testid={id}>
      <p className="text-sm font-medium">{label}</p>
      <p className="mt-0.5 text-xs text-zinc-500">{hint}</p>
      <div
        className="mt-2 flex h-24 items-center justify-center rounded-md border border-zinc-200 p-3"
        style={{ backgroundColor: background }}
      >
        {image ? (
          <img
            src={image.urls["400"] ?? image.src}
            alt={label}
            width={image.width}
            height={image.height}
            className="h-auto max-h-full w-auto max-w-full object-contain"
          />
        ) : (
          <span className="rounded bg-white/90 px-2 py-1 text-xs text-zinc-600">
            {labels.empty}
          </span>
        )}
      </div>
      <input
        ref={input}
        id={`${id}-file`}
        type="file"
        accept="image/jpeg,image/png,image/webp"
        className="sr-only"
        aria-label={label}
        disabled={disabled || upload.isPending}
        onChange={(e) => void onFile(e.target.files?.[0])}
      />
      <div className="mt-2 flex flex-wrap gap-2">
        <Button
          size="sm"
          busy={upload.isPending}
          disabled={disabled}
          onClick={() => input.current?.click()}
        >
          {upload.isPending ? labels.uploading : image ? labels.replace : labels.upload}
        </Button>
        {image ? (
          <Button
            size="sm"
            variant="ghost"
            disabled={disabled || upload.isPending}
            onClick={() => {
              setError(null);
              onChange(null);
            }}
          >
            {labels.remove}
          </Button>
        ) : null}
      </div>
      <FieldError text={error} />
    </div>
  );
}

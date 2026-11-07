/**
 * Upload, order and remove images (D18). Drag a tile to reorder; arrow buttons
 * do the same for keyboard and touch. The first image is the cover (R1).
 */
import { useRef, useState } from "react";

import type { MediaRead } from "~/api/generated/api";
import { useUploadMedia } from "~/api/queries/admin/catalog";
import { errorMessage } from "~/api/queries/admin/common";
import { ta } from "~/i18n/admin";

import { Button, FieldError, Input, cx } from "./ui";

const ACCEPTED_TYPES = ["image/jpeg", "image/png", "image/webp"];
const MAX_BYTES = 10 * 1024 * 1024;

export function fileError(file: File): string | null {
  if (!ACCEPTED_TYPES.includes(file.type)) return ta.rules.fileType(file.name);
  return file.size > MAX_BYTES ? ta.rules.fileTooBig(file.name) : null;
}

export interface ImageItem {
  media_id: string;
  alt: string;
  src: string;
  urls: Record<string, string>;
}

export function ImageManager({
  items,
  onChange,
  purpose,
  max = 8,
  disabled,
  error,
}: {
  items: ImageItem[];
  onChange: (items: ImageItem[]) => void;
  purpose: "product" | "banner" | "blog" | "page" | "brand";
  max?: number;
  disabled?: boolean;
  /** A required-image message from the form, shown with any upload errors. */
  error?: string;
}) {
  const upload = useUploadMedia();
  const input = useRef<HTMLInputElement>(null);
  const [drag, setDrag] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [uploadErrors, setUploadErrors] = useState<string[]>([]);

  const move = (from: number, to: number) => {
    if (to < 0 || to >= items.length || from === to) return;
    const next = [...items];
    const [it] = next.splice(from, 1);
    if (it) next.splice(to, 0, it);
    onChange(next);
  };

  const onFiles = async (files: FileList | null) => {
    if (!files?.length) return;
    setBusy(true);
    setUploadErrors([]);
    const added: ImageItem[] = [];
    const failed: string[] = [];
    try {
      for (const file of Array.from(files).slice(0, max - items.length)) {
        const rejected = fileError(file);
        if (rejected) {
          failed.push(rejected);
          continue;
        }
        try {
          const m: MediaRead = await upload.mutateAsync({ file, purpose, alt: "" });
          added.push({ media_id: m.id, alt: m.alt, src: m.urls["400"] ?? m.src, urls: m.urls });
        } catch (err) {
          failed.push(ta.rules.uploadFailed(file.name, errorMessage(err)));
        }
      }
    } finally {
      setBusy(false);
      if (input.current) input.current.value = "";
    }
    setUploadErrors(failed);
    if (added.length) onChange([...items, ...added]);
  };

  return (
    <div>
      <ul className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {items.map((img, i) => (
          <li
            key={img.media_id}
            draggable={!disabled}
            onDragStart={() => setDrag(i)}
            onDragOver={(e) => e.preventDefault()}
            onDrop={() => {
              if (drag !== null) move(drag, i);
              setDrag(null);
            }}
            className={cx(
              "rounded-md border border-zinc-200 bg-white p-2",
              drag === i && "opacity-50",
            )}
          >
            <div className="relative aspect-square overflow-hidden rounded bg-zinc-100">
              <img
                src={img.urls["400"] ?? img.src}
                alt={img.alt}
                width={400}
                height={400}
                loading="lazy"
                className="size-full object-cover"
              />
              {i === 0 ? (
                <span className="absolute top-1 left-1 rounded bg-zinc-900 px-1.5 py-0.5 text-[10px] font-medium text-white">
                  Sampul
                </span>
              ) : null}
            </div>
            <Input
              className="mt-2 py-1 text-xs"
              placeholder="Teks alt"
              aria-label="Teks alt"
              maxLength={200}
              value={img.alt}
              disabled={disabled}
              onChange={(e) =>
                onChange(items.map((x, j) => (j === i ? { ...x, alt: e.target.value } : x)))
              }
            />
            <div className="mt-2 flex justify-between gap-1">
              <Button
                size="sm"
                variant="ghost"
                aria-label="Geser kiri"
                disabled={disabled || i === 0}
                onClick={() => move(i, i - 1)}
              >
                ←
              </Button>
              <Button
                size="sm"
                variant="ghost"
                aria-label="Hapus gambar"
                disabled={disabled}
                onClick={() => onChange(items.filter((_, j) => j !== i))}
              >
                Hapus
              </Button>
              <Button
                size="sm"
                variant="ghost"
                aria-label="Geser kanan"
                disabled={disabled || i === items.length - 1}
                onClick={() => move(i, i + 1)}
              >
                →
              </Button>
            </div>
          </li>
        ))}
      </ul>
      {items.length < max ? (
        <div className="mt-3">
          <input
            ref={input}
            type="file"
            accept="image/jpeg,image/png,image/webp"
            multiple={max > 1}
            className="sr-only"
            id={`upload-${purpose}`}
            onChange={(e) => void onFiles(e.target.files)}
            disabled={disabled || busy}
          />
          <Button busy={busy} disabled={disabled} onClick={() => input.current?.click()}>
            {busy ? "Mengunggah…" : "Unggah gambar"}
          </Button>
          <p className="mt-1 text-xs text-zinc-500">
            JPG, PNG atau WebP, maks. 10 MB. {max > 1 ? `Hingga ${max} gambar.` : ""}
          </p>
        </div>
      ) : null}
      <FieldError text={error} />
      {uploadErrors.map((text) => (
        <FieldError key={text} text={text} />
      ))}
    </div>
  );
}

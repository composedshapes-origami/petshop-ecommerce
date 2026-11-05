import { useState } from "react";

import type { BannerIn, BannerRead } from "~/api/generated/api";
import { errorMessage } from "~/api/queries/admin/common";
import { useBanners, useDeleteBanner, useSaveBanner } from "~/api/queries/admin/content";
import { Can } from "~/components/admin/Guard";
import { ImageManager, type ImageItem } from "~/components/admin/ImageManager";
import {
  Badge,
  Button,
  Checkbox,
  ConfirmButton,
  DataTable,
  ErrorNote,
  Field,
  Input,
  Loading,
  Modal,
  PageHeader,
  Panel,
  Select,
} from "~/components/admin/ui";
import { RequiredMark } from "~/components/ui/RequiredMark";
import { ta } from "~/i18n/admin";
import { fmtDateTime, fromLocalInput, toLocalInput } from "~/lib/admin/format";
import { bannerApi, validateBanner } from "~/lib/admin/formRules";
import { usePermissions } from "~/lib/admin/permissions";
import { useFormErrors } from "~/lib/useFormErrors";

interface Form {
  title: string;
  subtitle: string;
  cta_label: string;
  link_url: string;
  placement: "hero" | "promo";
  position: number;
  starts_at: string;
  ends_at: string;
  is_active: boolean;
  image: ImageItem[];
  mobile: ImageItem[];
}

const img = (m: BannerRead["image"] | null | undefined): ImageItem[] =>
  m ? [{ media_id: m.id, alt: m.alt, src: m.src, urls: m.urls }] : [];

/** A11 Banners: homepage hero slider and promo blocks (M7). */
export default function Banners() {
  return (
    <Can section="content" page>
      <BannerList />
    </Can>
  );
}

function BannerList() {
  const { can } = usePermissions();
  const list = useBanners();
  const save = useSaveBanner();
  const del = useDeleteBanner();
  const [editing, setEditing] = useState<{ id: string | null; f: Form } | null>(null);
  const errors = useFormErrors(editing ? validateBanner(editing.f) : {}, editing, bannerApi);

  const open = (b?: BannerRead) =>
    setEditing({
      id: b?.id ?? null,
      f: {
        title: b?.title ?? "",
        subtitle: b?.subtitle ?? "",
        cta_label: b?.cta_label ?? "",
        link_url: b?.link_url ?? "",
        placement: b?.placement ?? "hero",
        position: b?.position ?? 0,
        starts_at: toLocalInput(b?.starts_at),
        ends_at: toLocalInput(b?.ends_at),
        is_active: b?.is_active ?? true,
        image: img(b?.image),
        mobile: img(b?.mobile_image),
      },
    });

  const submit = async () => {
    if (!editing) return;
    const f = editing.f;
    const image = f.image[0];
    if (!image) return;
    const body: BannerIn = {
      title: f.title,
      subtitle: f.subtitle,
      cta_label: f.cta_label,
      link_url: f.link_url || null,
      image_id: image.media_id,
      mobile_image_id: f.mobile[0]?.media_id ?? null,
      placement: f.placement,
      position: f.position,
      starts_at: fromLocalInput(f.starts_at),
      ends_at: fromLocalInput(f.ends_at),
      is_active: f.is_active,
    };
    await save.mutateAsync({ id: editing.id, body });
    setEditing(null);
  };
  const set = <K extends keyof Form>(key: K, v: Form[K]) =>
    editing && setEditing({ ...editing, f: { ...editing.f, [key]: v } });

  return (
    <>
      <PageHeader
        title="Banner"
        lead="Slider hero dan blok promo di beranda. Banner tampil sesuai jadwalnya."
        actions={
          can("content", "create") ? (
            <Button variant="primary" onClick={() => open()}>
              Tambah banner
            </Button>
          ) : null
        }
      />
      <Panel>
        {list.isPending ? (
          <Loading />
        ) : list.isError ? (
          <ErrorNote text={errorMessage(list.error)} />
        ) : (
          <DataTable
            rows={list.data}
            rowKey={(b) => b.id}
            empty="Belum ada banner."
            columns={[
              {
                key: "i",
                header: "",
                cell: (b) => (
                  <img
                    src={b.image.urls["400"] ?? b.image.src}
                    alt={b.image.alt}
                    width={120}
                    height={60}
                    className="h-12 w-24 rounded object-cover"
                  />
                ),
              },
              {
                key: "t",
                header: "Judul",
                cell: (b) => (
                  <div>
                    <p className="font-medium">{b.title}</p>
                    <p className="text-xs text-zinc-500">{b.link_url ?? "Tanpa tautan"}</p>
                  </div>
                ),
              },
              {
                key: "p",
                header: "Posisi",
                cell: (b) => `${b.placement === "hero" ? "Hero" : "Promo"} · ${b.position}`,
              },
              {
                key: "w",
                header: "Jadwal",
                cell: (b) => (
                  <span className="text-xs">
                    {b.starts_at ? fmtDateTime(b.starts_at) : "Sekarang"} –{" "}
                    {b.ends_at ? fmtDateTime(b.ends_at) : "Tanpa batas"}
                  </span>
                ),
              },
              {
                key: "s",
                header: ta.status,
                cell: (b) =>
                  b.is_live ? (
                    <Badge tone="green">Tayang</Badge>
                  ) : b.is_active ? (
                    <Badge tone="blue">Terjadwal</Badge>
                  ) : (
                    <Badge>Nonaktif</Badge>
                  ),
              },
              {
                key: "a",
                header: "",
                cell: (b) => (
                  <div className="flex justify-end gap-1">
                    {can("content", "update") ? (
                      <Button size="sm" onClick={() => open(b)}>
                        {ta.edit}
                      </Button>
                    ) : null}
                    {can("content", "delete") ? (
                      <ConfirmButton
                        size="sm"
                        label={ta.delete}
                        title={`Hapus banner ${b.title}?`}
                        body={ta.confirmDeleteBody}
                        confirmLabel={ta.delete}
                        onConfirm={() => del.mutateAsync(b.id)}
                      />
                    ) : null}
                  </div>
                ),
              },
            ]}
          />
        )}
      </Panel>
      <Modal
        open={editing !== null}
        onOpenChange={(o) => !o && setEditing(null)}
        title={editing?.id ? "Ubah banner" : "Banner baru"}
        wide
        footer={
          <>
            <Button onClick={() => setEditing(null)}>{ta.cancel}</Button>
            <Button
              variant="primary"
              busy={save.isPending}
              onClick={() => void errors.submit(submit)}
            >
              {ta.save}
            </Button>
          </>
        }
      >
        {editing ? (
          <div className="grid gap-x-4 sm:grid-cols-2">
            <Field label="Judul" required error={errors.of("title")}>
              {(id) => (
                <Input
                  id={id}
                  value={editing.f.title}
                  onChange={(e) => set("title", e.target.value)}
                />
              )}
            </Field>
            <Field label="Sub-judul" error={errors.of("subtitle")}>
              {(id) => (
                <Input
                  id={id}
                  value={editing.f.subtitle}
                  onChange={(e) => set("subtitle", e.target.value)}
                />
              )}
            </Field>
            <Field label="Teks tombol" error={errors.of("cta_label")}>
              {(id) => (
                <Input
                  id={id}
                  value={editing.f.cta_label}
                  onChange={(e) => set("cta_label", e.target.value)}
                />
              )}
            </Field>
            <Field label="Tautan" hint="/belanja atau https://…" error={errors.of("link_url")}>
              {(id) => (
                <Input
                  id={id}
                  value={editing.f.link_url}
                  onChange={(e) => set("link_url", e.target.value)}
                />
              )}
            </Field>
            <Field label="Tempat" error={errors.of("placement")}>
              {(id) => (
                <Select
                  id={id}
                  value={editing.f.placement}
                  onChange={(e) => set("placement", e.target.value as Form["placement"])}
                >
                  <option value="hero">Hero (slider atas)</option>
                  <option value="promo">Blok promo</option>
                </Select>
              )}
            </Field>
            <Field label={ta.position} error={errors.of("position")}>
              {(id) => (
                <Input
                  id={id}
                  type="number"
                  value={editing.f.position}
                  onChange={(e) => set("position", Number(e.target.value))}
                />
              )}
            </Field>
            <Field label="Mulai tayang (WIB)" error={errors.of("starts_at")}>
              {(id) => (
                <Input
                  id={id}
                  type="datetime-local"
                  value={editing.f.starts_at}
                  onChange={(e) => set("starts_at", e.target.value)}
                />
              )}
            </Field>
            <Field label="Berhenti tayang (WIB)" error={errors.of("ends_at")}>
              {(id) => (
                <Input
                  id={id}
                  type="datetime-local"
                  value={editing.f.ends_at}
                  onChange={(e) => set("ends_at", e.target.value)}
                />
              )}
            </Field>
            <div className="mb-4 sm:col-span-2">
              <Checkbox
                label="Aktif"
                checked={editing.f.is_active}
                onChange={(v) => set("is_active", v)}
              />
            </div>
            <div className="sm:col-span-2">
              <p className="mb-2 text-sm font-medium">
                Gambar
                <RequiredMark />
              </p>
              <ImageManager
                items={editing.f.image}
                onChange={(v) => set("image", v)}
                purpose="banner"
                max={1}
                error={errors.of("image_id")}
              />
            </div>
            <div className="mt-4 sm:col-span-2">
              <p className="mb-2 text-sm font-medium">Gambar ponsel (opsional)</p>
              <ImageManager
                items={editing.f.mobile}
                onChange={(v) => set("mobile", v)}
                purpose="banner"
                max={1}
              />
            </div>
          </div>
        ) : null}
      </Modal>
    </>
  );
}

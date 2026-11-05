import { useState } from "react";
import { useNavigate, useParams } from "react-router";

import type { BlogPostIn, BlogPostRead } from "~/api/generated/api";
import { errorMessage } from "~/api/queries/admin/common";
import { useDeletePost, usePost, useSavePost } from "~/api/queries/admin/content";
import { Can } from "~/components/admin/Guard";
import { ImageManager, type ImageItem } from "~/components/admin/ImageManager";
import { RichText } from "~/components/admin/RichText";
import {
  Button,
  ConfirmButton,
  ErrorNote,
  Field,
  Input,
  Loading,
  PageHeader,
  Panel,
  Select,
  Textarea,
} from "~/components/admin/ui";
import { ta } from "~/i18n/admin";
import { fromLocalInput, toLocalInput } from "~/lib/admin/format";
import { postApi, validatePost } from "~/lib/admin/formRules";
import { usePermissions } from "~/lib/admin/permissions";
import { useFormErrors } from "~/lib/useFormErrors";

/** A11 blog editor: /admin/content/blog/new and /admin/content/blog/:postId */
export default function PostEdit() {
  const { postId } = useParams();
  const q = usePost(postId);
  if (!postId)
    return (
      <Can section="content" action="create" page>
        <Editor />
      </Can>
    );
  return (
    <Can section="content" action="view" page>
      {q.isPending ? (
        <Loading />
      ) : q.isError ? (
        <ErrorNote text={errorMessage(q.error)} />
      ) : (
        <Editor key={q.data.updated_at} post={q.data} />
      )}
    </Can>
  );
}

function Editor({ post }: { post?: BlogPostRead }) {
  const navigate = useNavigate();
  const { can } = usePermissions();
  const save = useSavePost();
  const del = useDeletePost();
  const editable = post ? can("content", "update") : can("content", "create");
  const [f, setF] = useState({
    title: post?.title ?? "",
    slug: post?.slug ?? "",
    excerpt: post?.excerpt ?? "",
    body: post?.body ?? "",
    category: post?.category ?? "",
    tags: post?.tags.join(", ") ?? "",
    seo_title: post?.seo_title ?? "",
    meta_description: post?.meta_description ?? "",
    status: post?.status ?? "draft",
    published_at: toLocalInput(post?.published_at),
  });
  const [cover, setCover] = useState<ImageItem[]>(
    post?.cover
      ? [
          {
            media_id: post.cover.id,
            alt: post.cover.alt,
            src: post.cover.src,
            urls: post.cover.urls,
          },
        ]
      : [],
  );
  const set = <K extends keyof typeof f>(k: K, v: (typeof f)[K]) => setF((x) => ({ ...x, [k]: v }));
  const errors = useFormErrors(validatePost(f), f, postApi);

  const submit = async () => {
    const body: BlogPostIn = {
      title: f.title,
      slug: f.slug || null,
      excerpt: f.excerpt,
      body: f.body,
      cover_id: cover[0]?.media_id ?? null,
      category: f.category || null,
      tags: f.tags
        .split(",")
        .map((t) => t.trim())
        .filter(Boolean),
      seo_title: f.seo_title || null,
      meta_description: f.meta_description || null,
      status: f.status as "draft" | "published",
      published_at: fromLocalInput(f.published_at),
    };
    const saved = await save.mutateAsync({ id: post?.id ?? null, body });
    if (!post) void navigate(`/admin/content/blog/${saved.id}`, { replace: true });
  };

  return (
    <>
      <PageHeader
        title={post ? post.title : "Artikel baru"}
        back={{ to: "/admin/content/blog", label: "Blog" }}
        actions={
          post && can("content", "delete") ? (
            <ConfirmButton
              label={ta.delete}
              title={`Hapus "${post.title}"?`}
              body="Artikel disembunyikan dari blog."
              confirmLabel={ta.delete}
              onConfirm={() => del.mutateAsync(post.id).then(() => navigate("/admin/content/blog"))}
            />
          ) : null
        }
      />
      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="space-y-6">
          <Panel>
            <Field label="Judul" required error={errors.of("title")}>
              {(id) => (
                <Input
                  id={id}
                  value={f.title}
                  disabled={!editable}
                  onChange={(e) => set("title", e.target.value)}
                />
              )}
            </Field>
            <Field label={ta.slug} hint={ta.slugHint} error={errors.of("slug")}>
              {(id) => (
                <Input
                  id={id}
                  value={f.slug}
                  disabled={!editable}
                  onChange={(e) => set("slug", e.target.value.toLowerCase())}
                />
              )}
            </Field>
            <Field label="Ringkasan" error={errors.of("excerpt")}>
              {(id) => (
                <Textarea
                  id={id}
                  maxLength={300}
                  value={f.excerpt}
                  disabled={!editable}
                  onChange={(e) => set("excerpt", e.target.value)}
                />
              )}
            </Field>
            <Field label="Isi" error={errors.of("body")}>
              {(id) => <RichText id={id} value={f.body} onChange={(v) => set("body", v)} />}
            </Field>
          </Panel>
        </div>
        <div className="space-y-6">
          <Panel title="Terbit">
            <Field label={ta.status} error={errors.of("status")}>
              {(id) => (
                <Select
                  id={id}
                  value={f.status}
                  disabled={!editable}
                  onChange={(e) => set("status", e.target.value as "draft" | "published")}
                >
                  <option value="draft">Draf</option>
                  <option value="published">Terbit</option>
                </Select>
              )}
            </Field>
            <Field
              label="Tanggal terbit (WIB)"
              error={errors.of("published_at")}
              hint="Kosong = saat diterbitkan. Masa depan = terjadwal."
            >
              {(id) => (
                <Input
                  id={id}
                  type="datetime-local"
                  value={f.published_at}
                  disabled={!editable}
                  onChange={(e) => set("published_at", e.target.value)}
                />
              )}
            </Field>
            <Field label="Kategori" error={errors.of("category")}>
              {(id) => (
                <Input
                  id={id}
                  value={f.category}
                  disabled={!editable}
                  onChange={(e) => set("category", e.target.value)}
                />
              )}
            </Field>
            <Field label="Tag" hint="Pisahkan dengan koma" error={errors.of("tags")}>
              {(id) => (
                <Input
                  id={id}
                  value={f.tags}
                  disabled={!editable}
                  onChange={(e) => set("tags", e.target.value)}
                />
              )}
            </Field>
          </Panel>
          <Panel title="Gambar sampul">
            <ImageManager
              items={cover}
              onChange={setCover}
              purpose="blog"
              max={1}
              disabled={!editable}
            />
          </Panel>
          <Panel title="SEO">
            <Field
              label={ta.seoTitle}
              hint={`${f.seo_title.length}/70`}
              error={errors.of("seo_title")}
            >
              {(id) => (
                <Input
                  id={id}
                  maxLength={70}
                  value={f.seo_title}
                  disabled={!editable}
                  onChange={(e) => set("seo_title", e.target.value)}
                />
              )}
            </Field>
            <Field
              label={ta.metaDescription}
              hint={`${f.meta_description.length}/160`}
              error={errors.of("meta_description")}
            >
              {(id) => (
                <Textarea
                  id={id}
                  maxLength={160}
                  value={f.meta_description}
                  disabled={!editable}
                  onChange={(e) => set("meta_description", e.target.value)}
                />
              )}
            </Field>
          </Panel>
          {editable ? (
            <Button
              variant="primary"
              className="w-full"
              busy={save.isPending}
              onClick={() => void errors.submit(submit)}
            >
              {ta.save}
            </Button>
          ) : null}
        </div>
      </div>
    </>
  );
}

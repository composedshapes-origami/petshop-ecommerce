/**
 * Rich text editor for product descriptions, blog posts and pages (TipTap, D33).
 * It only produces the tags the backend allows (D30); the backend sanitises again
 * with nh3 on save, so this is for convenience, not security.
 */
import Link from "@tiptap/extension-link";
import { EditorContent, useEditor, type Editor } from "@tiptap/react";
import StarterKit from "@tiptap/starter-kit";
import { useEffect } from "react";

import { cx, useFieldContext } from "./ui";

const tools: {
  label: string;
  title: string;
  run: (e: Editor) => void;
  active?: (e: Editor) => boolean;
}[] = [
  {
    label: "B",
    title: "Tebal",
    run: (e) => e.chain().focus().toggleBold().run(),
    active: (e) => e.isActive("bold"),
  },
  {
    label: "I",
    title: "Miring",
    run: (e) => e.chain().focus().toggleItalic().run(),
    active: (e) => e.isActive("italic"),
  },
  {
    label: "H2",
    title: "Judul",
    run: (e) => e.chain().focus().toggleHeading({ level: 2 }).run(),
    active: (e) => e.isActive("heading", { level: 2 }),
  },
  {
    label: "H3",
    title: "Sub-judul",
    run: (e) => e.chain().focus().toggleHeading({ level: 3 }).run(),
    active: (e) => e.isActive("heading", { level: 3 }),
  },
  {
    label: "• List",
    title: "Daftar",
    run: (e) => e.chain().focus().toggleBulletList().run(),
    active: (e) => e.isActive("bulletList"),
  },
  {
    label: "1. List",
    title: "Daftar bernomor",
    run: (e) => e.chain().focus().toggleOrderedList().run(),
    active: (e) => e.isActive("orderedList"),
  },
  {
    label: "❝",
    title: "Kutipan",
    run: (e) => e.chain().focus().toggleBlockquote().run(),
    active: (e) => e.isActive("blockquote"),
  },
  {
    label: "Link",
    title: "Tautan",
    run: (e) => {
      const prev = (e.getAttributes("link").href as string | undefined) ?? "https://";
      const url = window.prompt("URL tautan (https://… atau /halaman)", prev);
      if (url === null) return;
      if (url === "") e.chain().focus().unsetLink().run();
      else if (/^(https?:\/\/|\/(?!\/)|mailto:|tel:)/i.test(url))
        e.chain().focus().setLink({ href: url }).run();
    },
    active: (e) => e.isActive("link"),
  },
  { label: "↶", title: "Batalkan", run: (e) => e.chain().focus().undo().run() },
  { label: "↷", title: "Ulangi", run: (e) => e.chain().focus().redo().run() },
];

export function RichText({
  value,
  onChange,
  id,
}: {
  value: string;
  onChange: (html: string) => void;
  id?: string;
}) {
  const invalid = useFieldContext()?.invalid;
  const editor = useEditor({
    extensions: [
      StarterKit.configure({
        heading: { levels: [2, 3, 4] },
        code: false,
        codeBlock: false,
        link: false,
      }),
      Link.configure({
        openOnClick: false,
        autolink: true,
        protocols: ["https", "http", "mailto", "tel"],
      }),
    ],
    content: value,
    immediatelyRender: false, // the admin renders on the client (D2)
    editorProps: {
      attributes: {
        ...(id ? { id } : {}),
        class: "prose-admin min-h-40 px-3 py-2 text-sm focus:outline-none",
      },
    },
    onUpdate: ({ editor: e }) => onChange(e.isEmpty ? "" : e.getHTML()),
  });

  // Follow external resets (e.g. the form loads the saved product).
  useEffect(() => {
    if (editor && value !== editor.getHTML() && !(value === "" && editor.isEmpty)) {
      editor.commands.setContent(value, { emitUpdate: false });
    }
  }, [editor, value]);

  return (
    <div
      className={cx(
        "rounded-md border bg-white focus-within:outline-2 focus-within:outline-zinc-900",
        invalid ? "border-red-600" : "border-zinc-300",
      )}
    >
      <div className="flex flex-wrap gap-1 border-b border-zinc-200 p-1">
        {tools.map((t) => (
          <button
            key={t.label}
            type="button"
            title={t.title}
            aria-label={t.title}
            disabled={!editor}
            onClick={() => editor && t.run(editor)}
            className={cx(
              "rounded px-2 py-1 text-xs font-medium text-zinc-700 hover:bg-zinc-100",
              editor && t.active?.(editor) && "bg-zinc-200 text-zinc-900",
            )}
          >
            {t.label}
          </button>
        ))}
      </div>
      <EditorContent editor={editor} />
    </div>
  );
}

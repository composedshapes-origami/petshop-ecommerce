/**
 * usednd-menu factories, created once at module level (D19, CLAUDE.md).
 * - sidebar: every /admin page, shows only what the user can List
 * - builder: Menu Builder (A13), 2 levels
 * - table:   RBAC matrix (A14), one role at a time, actions as the columns
 */
import { createDndMenu, type MenuNode } from "usednd-menu";

export const adminSidebar = createDndMenu({ mode: "production", layout: "sidebar", maxDepth: 2 });
export const menuBuilder = createDndMenu({ mode: "build", maxDepth: 2 });
export const accessTable = createDndMenu({ mode: "production", layout: "table", maxDepth: 2 });

/** API nodes (nullable fields, extra keys) → the library's MenuNode. */
export interface ApiNode {
  id: string;
  text: string;
  url?: string | null;
  icon?: string | null;
  children?: ApiNode[] | null;
}

export function toMenuNodes(nodes: ApiNode[]): MenuNode[] {
  return nodes.map((n) => ({
    id: n.id,
    text: n.text,
    ...(n.url ? { url: n.url } : {}),
    ...(n.icon ? { icon: n.icon } : {}),
    ...(n.children != null ? { children: toMenuNodes(n.children) } : {}),
  }));
}

export function fromMenuNodes(nodes: MenuNode[]): ApiNode[] {
  return nodes.map((n) => ({
    id: n.id,
    text: n.text,
    url: n.url ?? null,
    icon: n.icon ?? null,
    ...(n.children !== undefined ? { children: fromMenuNodes(n.children) } : {}),
  }));
}

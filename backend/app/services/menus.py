"""Menu trees for header, footer and admin (A13, D19).

Writes replace the whole tree (usednd-menu sends the full tree on change).
Only `flush()` here: the admin request's AuditDep commits (D27).
"""

import uuid
from collections.abc import Iterator

from sqlmodel import col, delete, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.admin_sections import section_for_url
from app.core.errors import AppError
from app.models.rbac import MenuKey, MenuNode, RolePermission
from app.schemas.rbac import MAX_DEPTH, MenuNodeIn, MenuNodeOut


async def get_tree(session: AsyncSession, menu_key: MenuKey) -> list[MenuNodeOut]:
    rows = (
        await session.exec(
            select(MenuNode)
            .where(MenuNode.menu_key == menu_key)
            .order_by(col(MenuNode.position), col(MenuNode.created_at))
        )
    ).all()
    children: dict[uuid.UUID | None, list[MenuNode]] = {}
    for row in rows:
        children.setdefault(row.parent_id, []).append(row)

    def build(parent: uuid.UUID | None) -> list[MenuNodeOut]:
        out: list[MenuNodeOut] = []
        for n in children.get(parent, []):
            out.append(
                MenuNodeOut(
                    id=n.id,
                    text=n.text,
                    url=n.url,
                    icon=n.icon,
                    children=build(n.id) if n.is_parent else None,
                    permission_key=n.permission_key,
                )
            )
        return out

    return build(None)


def _walk(
    nodes: list[MenuNodeIn], parent: uuid.UUID | None = None, depth: int = 1
) -> Iterator[tuple[MenuNodeIn, uuid.UUID | None, int, int]]:
    """Pre-order: (node, parent id, position, depth). Parents come before children."""
    for position, node in enumerate(nodes):
        yield node, parent, position, depth
        if node.children is not None:
            yield from _walk(node.children, node.id, depth + 1)


async def replace_tree(
    session: AsyncSession, menu_key: MenuKey, nodes: list[MenuNodeIn]
) -> dict[str, int]:
    flat = list(_walk(nodes))
    ids = [n.id for n, *_ in flat]
    if len(ids) != len(set(ids)):
        raise AppError("DUPLICATE_NODE", "Ada item menu yang ganda.", 422)
    too_deep = [str(n.id) for n, _, _, depth in flat if depth > MAX_DEPTH]
    if too_deep:
        raise AppError(
            "MENU_TOO_DEEP", f"Menu maksimal {MAX_DEPTH} tingkat.", 422, {"nodes": too_deep}
        )
    if menu_key == "admin":
        bad = [str(n.id) for n, *_ in flat if n.url and section_for_url(n.url) is None]
        if bad:
            raise AppError(
                "UNKNOWN_ADMIN_SECTION",
                "Tautan menu admin harus mengarah ke halaman admin yang ada.",
                422,
                {"nodes": bad},
            )

    existing = {
        n.id: n
        for n in (await session.exec(select(MenuNode).where(col(MenuNode.id).in_(ids)))).all()
    }
    foreign = [str(i) for i, n in existing.items() if n.menu_key != menu_key]
    if foreign:
        raise AppError("NODE_IN_OTHER_MENU", "Item ini milik menu lain.", 422, {"nodes": foreign})

    added = updated = 0
    for node, parent, position, _ in flat:
        key = section_for_url(node.url) if menu_key == "admin" else None
        row = existing.get(node.id)
        if row is None:
            row = MenuNode(id=node.id, menu_key=menu_key, text=node.text)
            session.add(row)
            added += 1
        else:
            updated += 1
            if row.permission_key != key:
                # Re-pointing a node must not carry its grants to another section (D26).
                await session.exec(
                    delete(RolePermission).where(col(RolePermission.menu_node_id) == row.id)
                )
        row.parent_id = parent
        row.position = position
        row.text = node.text
        row.url = node.url
        row.icon = node.icon
        row.is_parent = node.children is not None
        row.permission_key = key
        await session.flush()  # parents exist before their children

    removed = (
        await session.exec(
            delete(MenuNode).where(
                col(MenuNode.menu_key) == menu_key, col(MenuNode.id).not_in(ids or [uuid.uuid4()])
            )
        )
    ).rowcount
    await session.flush()
    return {"added": added, "updated": updated, "removed": removed}

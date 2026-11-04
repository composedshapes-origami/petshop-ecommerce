from fastapi.routing import APIRoute


def operation_id(route: APIRoute) -> str:
    """Stable, readable operation ids for the generated TS client (D3).

    `<first tag>_<function name>`, e.g. `system_health`, `cart_merge`.
    """
    tag = str(route.tags[0]) if route.tags else "default"
    return f"{tag}_{route.name}"

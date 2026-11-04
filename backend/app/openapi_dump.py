"""Write the OpenAPI schema to a file without starting a server or a database.

    uv run python -m app.openapi_dump ../frontend/openapi.json

The frontend's `bun run api:gen` reads that file (D3). CI regenerates it and
fails if the committed copy is stale.
"""

import json
import sys
from pathlib import Path

from app.main import create_app


def main() -> None:
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("openapi.json")
    schema = create_app().openapi()
    target.write_text(json.dumps(schema, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {target}")


if __name__ == "__main__":
    main()

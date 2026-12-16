"""python -m sheets_crm_mcp"""

from __future__ import annotations

import os

from dotenv import load_dotenv


def main() -> None:
    load_dotenv()
    import uvicorn

    port = int(os.environ.get("PORT", "8000"))
    # The app object is built in asgi.py, after dotenv has populated the environment.
    # A factory would also work; importing the module keeps `uvicorn sheets_crm_mcp.asgi:app` identical.
    uvicorn.run("sheets_crm_mcp.asgi:app", host="0.0.0.0", port=port)


if __name__ == "__main__":
    main()

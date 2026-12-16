"""Start the chatbot without remembering the uvicorn module path.

Usage, from this directory:
    python run.py
"""

from __future__ import annotations

import os

from dotenv import load_dotenv

load_dotenv()

import uvicorn


def main() -> None:
    port = int(os.environ.get("PORT", "8080"))
    uvicorn.run("app.main:app", host="0.0.0.0", port=port)


if __name__ == "__main__":
    main()

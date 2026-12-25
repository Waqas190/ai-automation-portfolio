#!/usr/bin/env python3
"""Start the Multi-Agent Lead Researcher interactive workspace."""

from __future__ import annotations

import uvicorn


def main() -> None:
    uvicorn.run(
        "multi_agent_lead_researcher.api:app",
        host="127.0.0.1",
        port=8110,
        reload=False,
    )


if __name__ == "__main__":
    main()

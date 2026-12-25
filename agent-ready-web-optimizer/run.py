#!/usr/bin/env python3
"""Start the Agent-Ready Web Optimizer interactive app."""

from __future__ import annotations

import uvicorn


def main() -> None:
    uvicorn.run(
        "agent_ready_web_optimizer.api:app",
        host="127.0.0.1",
        port=8100,
        reload=False,
    )


if __name__ == "__main__":
    main()

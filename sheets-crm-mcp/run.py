"""Start the server without an editable install.

Usage, from this directory:
    python run.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from sheets_crm_mcp.__main__ import main

if __name__ == "__main__":
    main()

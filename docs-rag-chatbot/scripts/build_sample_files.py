"""Create the sample PDF and Word document. Markdown and text are already in sample_docs/.

Run from this folder:
    python scripts/build_sample_files.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "sample_docs"


def write_plain_pdf(path: Path, lines: list[str]) -> None:
    """One-page PDF using the built-in Helvetica font. ASCII text only."""

    def literal(line: str) -> str:
        safe = line.encode("latin-1", "replace").decode("latin-1")
        return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    commands = ["BT", "/F1 16 Tf", "54 740 Td", "20 TL"]
    for index, line in enumerate(lines):
        text = f"({literal(line)}) Tj"
        commands.append(text if index == 0 else f"T* {text}")
    commands.append("ET")
    stream = ("\n".join(commands) + "\n").encode("latin-1")

    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Count 1 /Kids [3 0 R] >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n" + stream + b"endstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]

    pieces = [b"%PDF-1.4\n"]
    offsets = [0]
    for number, body in enumerate(objects, start=1):
        offsets.append(sum(len(piece) for piece in pieces))
        pieces.append(f"{number} 0 obj\n".encode("ascii") + body + b"\nendobj\n")
    xref_at = sum(len(piece) for piece in pieces)
    xref = [f"xref\n0 {len(objects) + 1}\n".encode("ascii"), b"0000000000 65535 f \n"]
    for offset in offsets[1:]:
        xref.append(f"{offset:010d} 00000 n \n".encode("ascii"))
    trailer = (
        f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_at}\n%%EOF\n"
    ).encode("ascii")
    path.write_bytes(b"".join(pieces + xref + [trailer]))


def write_wholesale_docx(path: Path) -> None:
    from docx import Document

    document = Document()
    document.add_heading("Wholesale accounts", level=1)
    document.add_paragraph(
        "Lumenfield Studio sells clay kits to shops. This note is the wholesale policy."
    )
    document.add_heading("Minimum order", level=2)
    document.add_paragraph(
        "The minimum first wholesale order is 8 clay kits. Later orders can be smaller."
    )
    document.add_heading("Payment terms", level=2)
    document.add_paragraph(
        "The first three orders are paid at checkout. After three paid orders, an approved "
        "account can use net-30 terms. Email wholesale@lumenfield.example to apply. "
        "Lumenfield Studio does not offer exclusivity by town."
    )
    document.save(path)


def main() -> None:
    DOCS.mkdir(parents=True, exist_ok=True)
    write_plain_pdf(
        DOCS / "gift-cards.pdf",
        [
            "Gift cards",
            "Lumenfield Studio gift cards do not expire.",
            "They can pay for workshops, clay kits, and membership months.",
            "They cannot be redeemed for cash.",
            "They cannot be used to buy another gift card.",
            "If a card code is lost, email gifts@lumenfield.example",
            "with the purchaser name and the studio will look it up once.",
        ],
    )
    write_wholesale_docx(DOCS / "wholesale-accounts.docx")
    print(f"Wrote {DOCS / 'gift-cards.pdf'}")
    print(f"Wrote {DOCS / 'wholesale-accounts.docx'}")


if __name__ == "__main__":
    sys.exit(main())

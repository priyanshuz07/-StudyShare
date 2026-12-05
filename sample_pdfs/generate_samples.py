"""Regenerate StudyShare's original sample PDF notes (standard library only).

Usage:  python sample_pdfs/generate_samples.py
Writes the PDFs next to this script. The text is original, written for StudyShare.
"""

from pathlib import Path

HERE = Path(__file__).resolve().parent

SAMPLES = {
    "calculus-limits-quick-notes.pdf": (
        "Calculus I - Limits: Quick Notes",
        [
            "1. A limit describes the value f(x) approaches as x approaches a point.",
            "2. If left and right limits differ, the two-sided limit does not exist.",
            "3. Direct substitution works whenever f is continuous at the point.",
            "4. For 0/0 forms, try factoring, rationalising or a known standard limit.",
            "5. Standard limit: sin(x)/x -> 1 as x -> 0 (x measured in radians).",
            "6. Squeeze rule: if g <= f <= h and g, h share a limit L, so does f.",
            "Practice: find the limit of (x^2 - 9)/(x - 3) as x -> 3.  Answer: 6.",
        ],
    ),
    "newtons-laws-summary.pdf": (
        "Physics - Newton's Laws: One-Page Summary",
        [
            "First law: a body keeps its state of rest or uniform motion",
            "unless a net external force acts on it (inertia).",
            "Second law: net force = mass x acceleration  (F = m a).",
            "Third law: forces come in equal and opposite pairs acting on",
            "two different bodies.",
            "Tip: always draw a free-body diagram before writing equations.",
            "Units: force in newtons (N), where 1 N = 1 kg m/s^2.",
        ],
    ),
    "periodic-trends-cheat-sheet.pdf": (
        "Chemistry - Periodic Trends Cheat Sheet",
        [
            "Atomic radius: decreases across a period, increases down a group.",
            "Ionisation energy: increases across a period, decreases down a group.",
            "Electronegativity: follows ionisation energy; fluorine is highest.",
            "Metallic character: increases down a group and towards the left.",
            "Why: nuclear charge grows across a period, while new shells are",
            "added down a group, shielding the outer electrons.",
        ],
    ),
    "data-structures-big-o.pdf": (
        "Computer Science - Data Structures and Big-O",
        [
            "Array: index O(1), search O(n), insert at end O(1) amortised.",
            "Linked list: insert at head O(1), search O(n).",
            "Hash table: average insert / lookup O(1), worst case O(n).",
            "Binary search tree (balanced): search / insert / delete O(log n).",
            "Heap: get-min O(1), insert and extract-min O(log n).",
            "Rule of thumb: pick the structure that makes your most frequent",
            "operation cheapest.",
        ],
    ),
    "ohms-law-and-circuits.pdf": (
        "Electronics - Ohm's Law and Simple Circuits",
        [
            "Ohm's law: V = I x R (volts, amperes, ohms).",
            "Series resistors: R_total = R1 + R2 + ...; the same current flows.",
            "Parallel resistors: 1/R_total = 1/R1 + 1/R2 + ...; same voltage.",
            "Power: P = V x I = I^2 R = V^2 / R (watts).",
            "Example: 12 V across 4 ohms gives 3 A and dissipates 36 W.",
        ],
    ),
    "supply-and-demand-basics.pdf": (
        "Economics - Supply and Demand Basics",
        [
            "Law of demand: as price rises, quantity demanded usually falls.",
            "Law of supply: as price rises, quantity supplied usually rises.",
            "Equilibrium: the price at which quantity demanded equals supplied.",
            "A shift of the whole curve comes from a non-price factor, such as",
            "income, tastes, input costs or the price of related goods.",
            "Price ceiling below equilibrium -> shortage; floor above -> surplus.",
        ],
    ),
}


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def build_pdf(title: str, lines: list[str]) -> bytes:
    """Build a minimal, valid single-page PDF (A4) with a title and body text."""
    content = [
        "0.55 0.45 0.85 rg 0 792 595 50 re f",           # lavender header band
        "BT /F2 20 Tf 0.12 0.10 0.25 rg 56 750 Td",
        f"({_escape(title)}) Tj ET",
        "BT /F1 9 Tf 0.45 0.42 0.55 rg 56 728 Td (StudyShare sample notes - original demonstration content) Tj ET",
        "BT /F1 12 Tf 0.15 0.15 0.2 rg 56 690 Td 18 TL",
    ]
    for line in lines:
        content.append(f"({_escape(line)}) Tj T*")
    content.append("ET")
    stream = "\n".join(content).encode("latin-1")

    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
        b"/Resources << /Font << /F1 4 0 R /F2 5 0 R >> >> /Contents 6 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Title (" + _escape(title).encode("latin-1") + b") /Producer (StudyShare sample generator) >>",
    ]

    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R /Info {len(objects)} 0 R >>\n"
        f"startxref\n{xref}\n%%EOF\n"
    ).encode()
    return bytes(out)


def main():
    for filename, (title, lines) in SAMPLES.items():
        path = HERE / filename
        path.write_bytes(build_pdf(title, lines))
        print(f"wrote {path.name} ({path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()

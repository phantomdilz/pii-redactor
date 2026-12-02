import json
import re
import sys
from pathlib import Path

import pymupdf

DPI = 150


def load_patterns():
    folder = Path(__file__).resolve().parent
    built_in = json.loads((folder / "patterns.json").read_text(encoding="utf-8"))
    patterns = [(name, re.compile(value, re.IGNORECASE)) for name, value in built_in.items()]
    local_file = folder / "patterns.local.json"
    if local_file.exists():
        local = json.loads(local_file.read_text(encoding="utf-8"))
        patterns.extend(
            (name, re.compile(r"\s+".join(map(re.escape, value.split())), re.IGNORECASE))
            for name, value in local.items() if value and value.strip()
        )
    return patterns


def mask(value):
    return "***" + (value[-4:] if len(value) > 4 else "")


def redact_pdf(source, patterns, label):
    output = source.with_name(f"{source.stem}_redacted.pdf")
    log = output.with_suffix(".log.txt")
    entries = []
    zoom = DPI / 72
    with pymupdf.open(source) as doc, pymupdf.open() as redacted:
        for page in doc:
            page.apply_redactions()
        doc.bake()

        for page in doc:
            number = page.number + 1
            clip = page.rect * page.derotation_matrix
            text = page.get_text(clip=clip)
            if not text.strip():
                print(f"WARNING {label}, page {number} has no extractable text. Check for a scan.")
            pix = page.get_pixmap(dpi=DPI)
            matrix = page.rotation_matrix * pymupdf.Matrix(zoom, zoom)
            for name, pattern in patterns:
                for match in pattern.finditer(text):
                    value = match.group()
                    found = page.search_for(" ".join(value.split()), clip=clip)
                    if not found:
                        return False
                    for rect in found:
                        pix.set_rect((rect * matrix).irect + (-2, -2, 2, 2), (0, 0, 0))
                    entries.append(f"Page {number} | {name} | {mask(value)}\n")

            new_page = redacted.new_page(width=page.rect.width, height=page.rect.height)
            new_page.insert_image(new_page.rect, pixmap=pix)

        output.touch(exist_ok=False)
        try:
            redacted.save(output, garbage=4, deflate=True)
            log.write_text("".join(entries), encoding="utf-8")
        except Exception:
            output.unlink()
            raise
        return True


def main(filenames):
    if not filenames:
        print("Usage: python redact_pdf.py <pdf> [<pdf> ...]")
        return 1
    try:
        patterns = load_patterns()
    except Exception:
        print("WARNING PDFs NOT redacted. Check the pattern files.")
        return 1

    failed = False
    for filename in filenames:
        source = Path(filename)
        label = source.name
        try:
            passed = redact_pdf(source, patterns, label)
        except FileExistsError:
            print(f"WARNING {label} NOT redacted. The output PDF already exists.")
        except Exception:
            print(f"WARNING {label} NOT redacted. Could not process the PDF.")
        else:
            if passed:
                print(f"{label} redacted.")
                continue
            print(f"WARNING {label} NOT redacted. A match remains without a redaction area.")
        failed = True
    return int(failed)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

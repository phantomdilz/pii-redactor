import json
import re
import sys
from pathlib import Path

import pymupdf


def load_patterns():
    folder = Path(__file__).resolve().parent
    built_in = json.loads((folder / "patterns.json").read_text(encoding="utf-8"))
    patterns = [(name, re.compile(value, re.IGNORECASE)) for name, value in built_in.items()]
    local_file = folder / "patterns.local.json"
    if local_file.exists():
        local = json.loads(local_file.read_text(encoding="utf-8"))
        patterns.extend(
            (name, re.compile(re.escape(value), re.IGNORECASE))
            for name, value in local.items() if value
        )
    return patterns


def mask(value):
    return "***" + (value[-4:] if len(value) > 4 else "")


def redact_pdf(source, patterns, label):
    output = source.with_name(f"{source.stem}_redacted.pdf")
    log = output.with_suffix(".log.txt")
    entries = []
    with pymupdf.open(source) as doc:
        for page in doc:
            number = page.number + 1
            for annot in list(page.annots()):
                page.delete_annot(annot)
            for link in page.get_links():
                page.delete_link(link)
            for widget in list(page.widgets()):
                page.delete_widget(widget)

            text = page.get_text()
            if not text.strip():
                print(f"WARNING {label}, page {number} has no extractable text. Check for a scan.")
            for name, pattern in patterns:
                for match in pattern.finditer(text):
                    value = match.group()
                    for rect in page.search_for(value):
                        page.add_redact_annot(rect, fill=(0, 0, 0))
                    entries.append(f"Page {number} | {name} | {mask(value)}\n")
            page.apply_redactions()

        doc.set_metadata({})
        doc.del_xml_metadata()
        output.touch(exist_ok=False)
        try:
            doc.save(output, garbage=4, deflate=True)
            log.write_text("".join(entries), encoding="utf-8")
            with pymupdf.open(output) as saved:
                for page in saved:
                    text = page.get_text()
                    if any(pattern.search(text) for _, pattern in patterns):
                        break
                else:
                    return True
        except Exception:
            output.unlink()
            raise
        output.unlink()
        return False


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
            print(f"WARNING {label} NOT redacted. A match remains in the saved copy.")
        failed = True
    return int(failed)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

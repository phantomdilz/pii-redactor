import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pymupdf

import redact_pdf


def test_redacts_text_and_removes_pdf_details(tmp_path):
    folder = Path(redact_pdf.__file__).parent
    for name in ("redact_pdf.py", "patterns.json"):
        shutil.copyfile(folder / name, tmp_path / name)
    (tmp_path / "patterns.local.json").write_text(
        json.dumps({"Name": "Jane Example"}), encoding="utf-8"
    )
    values = {
        "SSN": "123-45-6789",
        "Card or account": "4111 1111 1111 1111",
        "Date of birth": "12/31/1990",
        "Email": "jane@example.test",
        "US phone": "(202) 555-0100",
        "Name": "JANE EXAMPLE",
    }
    source = tmp_path / "sample form.pdf"
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((72, 72), "\n".join(["Sample form", *values.values()]))
        page.add_text_annot((72, 200), "Sample note")
        page.insert_link({
            "kind": pymupdf.LINK_URI,
            "from": pymupdf.Rect(72, 245, 140, 260),
            "uri": "https://example.test",
        })
        widget = pymupdf.Widget()
        widget.field_type = pymupdf.PDF_WIDGET_TYPE_TEXT
        widget.field_name = "Sample field"
        widget.field_value = "Sample value"
        widget.rect = pymupdf.Rect(72, 275, 180, 295)
        page.add_widget(widget)
        doc.set_metadata({"author": "Jane Example", "title": "Sample form"})
        doc.set_xml_metadata("<sample>Jane Example</sample>")
        doc.save(source)
    original = source.read_bytes()

    result = subprocess.run(
        [sys.executable, str(tmp_path / "redact_pdf.py"), str(source)],
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert source.read_bytes() == original
    with pymupdf.open(tmp_path / "sample form_redacted.pdf") as saved:
        page = saved[0]
        assert page.get_text().strip() == "Sample form"
        keys = ("title", "author", "subject", "keywords", "creator", "producer",
                "creationDate", "modDate", "trapped")
        assert all(not saved.metadata[key] for key in keys)
        assert not saved.get_xml_metadata()
        assert not list(page.annots()) and not page.get_links() and not list(page.widgets())
    log = (tmp_path / "sample form_redacted.log.txt").read_text(encoding="utf-8")
    lines = log.splitlines()
    for name, value in values.items():
        assert f"Page 1 | {name} | ***{value[-4:]}" in lines
        assert value not in log
    assert all(value not in result.stdout + result.stderr for value in values.values())


def test_image_only_page_warns_and_keeps_copy(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(redact_pdf, "load_patterns", lambda: [])
    source = tmp_path / "scan.pdf"
    pixels = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 4, 4), False)
    pixels.clear_with(200)
    with pymupdf.open() as doc:
        doc.new_page().insert_image(pymupdf.Rect(10, 10, 50, 50), pixmap=pixels)
        doc.save(source)

    assert redact_pdf.main([source]) == 0
    assert "WARNING scan.pdf, page 1 has no extractable text" in capsys.readouterr().out
    with pymupdf.open(tmp_path / "scan_redacted.pdf") as saved:
        assert saved[0].get_images()


def test_saved_match_fails_and_batch_continues(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(redact_pdf, "load_patterns", lambda: [("Name", re.compile("Jane Example"))])
    monkeypatch.setattr(pymupdf.Page, "search_for", lambda page, value: [])
    first, second = tmp_path / "first.pdf", tmp_path / "second.pdf"
    for path, value in ((first, "Jane Example"), (second, "Sample form")):
        with pymupdf.open() as doc:
            doc.new_page().insert_text((72, 72), value)
            doc.save(path)

    assert redact_pdf.main([first, second]) == 1
    assert "WARNING first.pdf NOT redacted" in capsys.readouterr().out
    assert not (tmp_path / "first_redacted.pdf").exists()
    assert (tmp_path / "second_redacted.pdf").exists()

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pymupdf

import redact_pdf


def test_load_patterns_matches_name_variants(tmp_path, monkeypatch):
    monkeypatch.setattr(redact_pdf, "__file__", str(tmp_path / "redact_pdf.py"))
    (tmp_path / "patterns.json").write_text("{}", encoding="utf-8")
    (tmp_path / "patterns.local.json").write_text(
        json.dumps({
            "Name": "Jane Ann Example", "Name 2": "Sam Sample",
            "Name 3": "Pat Lee Ray Sample", "Contact": "Jane Ann Example",
            "Name 4": "Jane A Example",
            "Name 5": "Jane D'Arcy Example",
            "Name 6": "Jane Example",
        }),
        encoding="utf-8",
    )
    patterns = dict(redact_pdf.load_patterns())
    for label, variants in {
        "Name": (
            "Jane Ann Example", "Jane A. Example", "Jane A Example",
            "Jane Example", "Example, Jane Ann", "Example, Jane A.",
            "jane\nann example",
            "Example , Jane Ann",
        ),
        "Name 2": ("Sam Q. Sample", "Sample, Sam Q"),
        "Name 3": ("Pat L. Ray Sample", "Sample, Pat R."),
        "Name 6": ("JANE MARIE EXAMPLE", "Example, Jane Marie", "Jane D'Arcy Example"),
    }.items():
        for variant in variants:
            assert patterns[label].fullmatch(variant), (label, variant)
    assert patterns["Name"].search("Example, Jane arrived")[0] == "Example, Jane"
    assert not patterns["Name"].search("Example, Janet signed")
    assert patterns["Name 4"].search("Example, Jane A.")[0] == "Example, Jane A."
    assert patterns["Name 5"].search("Example, Jane D'Arcy")[0] == "Example, Jane D'Arcy"
    assert patterns["Name 5"].search("Jane D'Arcy Example")[0] == "Jane D'Arcy Example"
    assert patterns["Name 5"].search("Example, Jane D.")[0] == "Example, Jane D."
    assert patterns["Contact"].fullmatch("jane\nann example")
    assert not patterns["Contact"].search("Jane A. Example")


def test_redacts_pixels_and_drops_pdf_details(tmp_path):
    folder = Path(redact_pdf.__file__).parent
    for name in ("redact_pdf.py", "patterns.json"):
        shutil.copyfile(folder / name, tmp_path / name)
    card_pattern = json.loads((tmp_path / "patterns.json").read_text(encoding="utf-8"))["Card or account"]
    assert re.findall(card_pattern, "123456789012345\u20289876 543210") == ["123456789012345", "9876 543210"]
    (tmp_path / "patterns.local.json").write_text(
        json.dumps({"Name": "Jane Example", "Address": "123 Sample Street"}), encoding="utf-8"
    )
    source = tmp_path / "sample form.pdf"
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((72, 72), "123 Sample\nStreet\n000-00-6789\nSample form\n000-00-6789")
        page.insert_text((72, 180), "123456789012345\n9876 543210")
        line = "JANE MARIE EXAMPLE - INDIVIDUAL - TOD"
        page.insert_text((540 - pymupdf.get_text_length(line, "hebo", 11), 360), line, fontname="hebo", fontsize=11)
        page.insert_text((72, 380), "Account # Q12-345678")
        widget = pymupdf.Widget()
        widget.field_type = pymupdf.PDF_WIDGET_TYPE_TEXT
        widget.field_name = "Sample field"
        widget.field_value = "Jane Example"
        widget.rect = pymupdf.Rect(72, 275, 180, 295)
        page.add_widget(widget)
        doc.set_toc([[1, "Jane Example", 1]])
        doc.embfile_add("sample.txt", b"Jane Example")
        doc.set_metadata({"author": "Jane Example", "title": "Sample form"})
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
        assert not page.get_text()
        assert not list(page.annots()) and not list(page.widgets())
        assert not saved.get_toc() and not saved.embfile_count()
        assert not saved.metadata["author"] and not saved.metadata["title"]
        (image,) = page.get_images()
        pix = pymupdf.Pixmap(saved, image[0])
    with pymupdf.open(source) as doc:
        doc.bake()
        for value in ("000-00-6789", "123 Sample", "Street", "Jane Example", "123456789012345", "9876 543210",
                      "JANE MARIE EXAMPLE", "Q12-345678"):
            rects = doc[0].search_for(value)
            assert len(rects) == (2 if value == "000-00-6789" else 1)
            for rect in rects:
                center = (rect.tl + rect.br) * (150 / 144)
                assert pix.pixel(int(center.x), int(center.y)) == (0, 0, 0), value
    log = (tmp_path / "sample form_redacted.log.txt").read_text(encoding="utf-8")
    assert set(log.splitlines()) == {
        "Page 1 | Address | ***reet",
        "Page 1 | Card or account | ***2345",
        "Page 1 | Card or account | ***3210",
        "Page 1 | Card or account | ***5678",
        "Page 1 | Card or account | ***6789",
        "Page 1 | Name | ***MPLE",
        "Page 1 | Name | ***mple",
        "Page 1 | SSN | ***6789",
    }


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


def test_unlocated_match_fails_and_batch_continues(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(redact_pdf, "load_patterns", lambda: [("Name", re.compile(r"\n(?=Jane Example)"))])
    first, second = tmp_path / "first.pdf", tmp_path / "second.pdf"
    for path, value in ((first, "Sample form\nJane Example"), (second, "Sample form")):
        with pymupdf.open() as doc:
            doc.new_page().insert_text((72, 72), value)
            doc.save(path)

    assert redact_pdf.main([first, second]) == 1
    assert "WARNING first.pdf NOT redacted. A match remains" in capsys.readouterr().out
    assert not (tmp_path / "first_redacted.pdf").exists()
    assert not (tmp_path / "first_redacted.log.txt").exists()
    assert (tmp_path / "second_redacted.pdf").exists()

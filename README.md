# PDF redactor

This tool makes a redacted copy of each PDF on your PC. The copy contains only
page images with matching areas blacked out. You cannot select or search its
text. The copy omits bookmarks, attachments, form data, and metadata.
Your original PDFs stay intact.

## Set up on Windows

1. Open a terminal in this folder and run `pip install -r requirements.txt`.
2. Copy `patterns.local.example.json` to `patterns.local.json`.
3. Replace the sample values with your name and address. Keep the labels.

   For labels that start with `Name`, enter the first name, any middle names, and the last name in that order.
   The tool also matches the last name first when a comma follows it.
   Each middle name can appear in full, as an initial with or without a period, or be absent.
   If you enter no middle name, the tool still allows one middle initial with or without a period.
   Add a label such as `Name 2` for another person.

4. Press **Win+R**, enter `shell:sendto`, and press **Enter**.
5. Copy `Redact PII.cmd` into that folder.
6. In the copy, replace `%~dp0redact_pdf.py` with the full path to `redact_pdf.py`.
   Keep the quotation marks around the path.

## Redact PDFs

Select the PDFs in Explorer and choose **Send to → Redact PII**.
Or run `python redact_pdf.py <pdf> [<pdf> ...]` in a terminal.

The tool puts `<name>_redacted.pdf` and `<name>_redacted.log.txt` next to each
original. The log shows the page number, pattern name, and a masked match such
as `***6789`. If the output PDF already exists, the tool leaves it in place.

If the tool cannot locate a match on a page, it warns and skips that PDF. It
warns if a page has no extractable text. The tool has no optical character
recognition (OCR), so it cannot check text in scans or images.

Open each redacted PDF and check every page by eye before you share it.

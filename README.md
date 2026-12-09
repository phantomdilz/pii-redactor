# PDF redactor

This tool makes a redacted copy of each PDF on your PC. The copy contains only
page images with matching areas blacked out. You cannot select or search its
text. The copy omits bookmarks, attachments, form data, and metadata.
Your original PDFs stay intact.

## Set up on Windows

You need [Python 3.11 or newer](https://www.python.org/downloads/) and
[Git](https://git-scm.com/download/win). Run the commands below in PowerShell.

1. Download the tool into your user folder:

   ```powershell
   git clone https://github.com/phantomdilz/pii-redactor $env:USERPROFILE\pii-redactor
   ```

2. Install the libraries it needs:

   ```powershell
   cd $env:USERPROFILE\pii-redactor; python -m pip install -r requirements.txt
   ```

3. Create your own patterns file and open it:

   ```powershell
   Copy-Item patterns.local.example.json patterns.local.json; notepad patterns.local.json
   ```

   Replace the sample values with your name and address. Keep the labels, and save the file.
   Git does not upload this file, so your details stay on your PC.

   For labels that start with `Name`, enter the first name, any middle names, and the last name in that order.
   The tool also matches the last name first when a comma follows it.
   Each middle name can appear in full, as an initial with or without a period, or be absent.
   If you enter no middle name, the tool still allows one middle word, in full or as an initial, such as `Jane Marie Example`.
   Add a label such as `Name 2` for another person.

4. Add the tool to the right-click **Send to** menu:
   - Press **Win+R**, enter `shell:sendto`, and press **Enter**.
   - Copy `Redact PII.cmd` from the `pii-redactor` folder into the folder that opens.
   - Open the copy in Notepad. Replace `%~dp0redact_pdf.py` with the full path to
     `redact_pdf.py`, such as `C:\Users\<you>\pii-redactor\redact_pdf.py`.
     Keep the quotation marks around the path, and save the file.

To update the tool later, run `git pull` in the `pii-redactor` folder.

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

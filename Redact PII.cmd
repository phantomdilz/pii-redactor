@echo off
setlocal
python "%~dp0redact_pdf.py" %*
set result=%errorlevel%
pause
exit /b %result%

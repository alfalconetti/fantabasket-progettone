@echo off
rem Ripristino da Windows (v8.12.0): lancia scripts\ripristina.ps1 senza dover cambiare la policy di PowerShell.
rem   scripts\ripristina.cmd backup_progettone_AAAAMMGG_HHMM.zip [--minimo] [--emergenza]
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0ripristina.ps1" %*
exit /b %ERRORLEVEL%

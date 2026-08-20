@echo off
cd /d C:\Users\alfre\Desktop\gestao_escola_v2
call venv\Scripts\activate.bat
flask --app run.py regularidade-financeira-processar
exit /b %ERRORLEVEL%

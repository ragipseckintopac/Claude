@echo off
cd /d "%~dp0"
pyinstaller --noconfirm --noconsole --onefile --name InstagramPaylas -p . instapaylas\__main__.py

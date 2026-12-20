#!/usr/bin/env sh
set -e
cd "$(dirname "$0")"
pyinstaller --noconfirm --noconsole --onefile --name InstagramPaylas -p . instapaylas/__main__.py

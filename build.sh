#!/usr/bin/env sh
set -e
cd "$(dirname "$0")"
pyinstaller --noconfirm --noconsole --onefile --name InstagramPaylas --add-data "instapaylas/addons/studio/assets:instapaylas/addons/studio/assets" -p . instapaylas/__main__.py

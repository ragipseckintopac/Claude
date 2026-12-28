#!/usr/bin/env sh
set -e
cd "$(dirname "$0")"
pyinstaller --noconfirm --noconsole --onefile --name InstagramPaylas --add-data "instapaylas/addons/studio/assets:instapaylas/addons/studio/assets" --add-data "instapaylas/addons/brand/assets:instapaylas/addons/brand/assets" -p . instapaylas/__main__.py

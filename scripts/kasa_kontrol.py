"""Derlenmiş programda anahtar kasasının çalıştığını doğrular (GitHub derlemesinde çalışır)."""
import secrets
import sys

from instapaylas.addons.vault import default_vault

name = "kontrol-" + secrets.token_hex(4)
vault = default_vault()
try:
    vault.set(name, "deneme")
    ok = vault.get(name) == "deneme"
finally:
    vault.delete(name)
print("Kasa çalışıyor".encode("ascii", "replace").decode() if ok else "HATA")
sys.exit(0 if ok and vault.get(name) is None else 1)

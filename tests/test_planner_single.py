import os
import subprocess
import sys

import pytest
from PySide6.QtCore import QLockFile
from PySide6.QtWidgets import QMainWindow

from instapaylas.addons.planner import single as mod
from instapaylas.storage import data_dir

SECOND = """
import sys
from PySide6.QtWidgets import QApplication, QMainWindow
from instapaylas.addons.planner import single
app = QApplication([])
w = QMainWindow()
one = single.install(w)
print("sahip" if one.owner else "sahip degil", flush=True)
{after}
"""


def second(after=""):
    return subprocess.Popen([sys.executable, "-c", SECOND.format(after=after)],
                            stdout=subprocess.PIPE, text=True, env=dict(os.environ))


@pytest.fixture
def window(qtbot):
    w = QMainWindow()
    qtbot.addWidget(w)
    yield w
    one = getattr(w, "single_instance", None)
    if one:
        one.release()


def test_second_asks_first_to_show_and_exits(window, qtbot):
    one = mod.install(window)
    assert one.owner and window.single_instance is one
    with qtbot.waitSignal(one.show_requested, timeout=15000):
        p = second()
    qtbot.waitUntil(lambda: p.poll() is not None, timeout=10000)
    assert p.returncode == 0 and p.stdout.read() == ""


def test_unresponsive_first_opens_without_plans(window):
    data_dir().mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(data_dir() / "program.lock"))
    assert lock.tryLock(0)
    assert mod.install(window).owner is False


def test_crashed_owner_does_not_block(window):
    p = second("import os; os._exit(9)")
    assert p.wait(20) == 9 and "sahip\n" == p.stdout.read()
    assert mod.install(window).owner


def test_lock_is_per_data_folder(window, tmp_path, monkeypatch):
    assert mod.install(window).owner
    monkeypatch.setenv("INSTAPAYLAS_CONFIG", str(tmp_path / "baska" / "c.json"))
    p = second()
    assert p.wait(20) == 0 and p.stdout.read() == "sahip\n"


def test_release_allows_new_owner(window):
    mod.install(window).release()
    p = second()
    assert p.wait(20) == 0 and p.stdout.read() == "sahip\n"


def test_unwritable_folder_is_not_owner(window, tmp_path, monkeypatch):
    (tmp_path / "dosya").write_text("x")
    monkeypatch.setenv("INSTAPAYLAS_CONFIG", str(tmp_path / "dosya" / "c.json"))
    assert mod.install(window).owner is False


def test_is_the_first_addon():
    from instapaylas import addons
    assert addons.ADDONS[0][0] == "tek_kopya"

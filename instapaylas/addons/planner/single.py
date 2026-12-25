"""Programın tek kopyası: ikinci kez açılırsa çalışan pencere öne gelir, yeni açılan kapanır.

Saatin yanında çalışan program unutulup yeniden açılabilir; iki kopya aynı planı iki kez paylaşırdı.
"""
from __future__ import annotations

import hashlib

from PySide6.QtCore import QLockFile, QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

from ...storage import data_dir

ASK, OK = b"goster", b"tamam"


def _server_name() -> str:
    return "instapaylas-" + hashlib.sha256(str(data_dir().absolute()).encode()).hexdigest()[:16]


class SingleInstance(QObject):
    show_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._name = _server_name()
        self._server: QLocalServer | None = None
        try:
            data_dir().mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        self._lock = QLockFile(str(data_dir() / "program.lock"))
        self._lock.setStaleLockTime(0)  # süreç yaşadıkça geçerli; çökerse kendiliğinden düşer
        self.owner = self._lock.tryLock(0)
        if self.owner:
            self._listen()

    def _listen(self) -> None:
        QLocalServer.removeServer(self._name)
        self._server = QLocalServer(self)
        self._server.setSocketOptions(QLocalServer.UserAccessOption)
        self._server.newConnection.connect(self._connected)
        self._server.listen(self._name)

    def _connected(self) -> None:
        while self._server is not None and self._server.hasPendingConnections():
            socket = self._server.nextPendingConnection()
            socket.readyRead.connect(self._asked)
            socket.disconnected.connect(socket.deleteLater)
            if socket.bytesAvailable():
                self._answer(socket)

    def _asked(self) -> None:
        self._answer(self.sender())

    def _answer(self, socket) -> None:
        if bytes(socket.readAll()).startswith(ASK):
            socket.write(OK)
            socket.flush()
            self.show_requested.emit()

    def ask_owner(self) -> bool:
        """Çalışan kopyadan penceresini göstermesini ister. Cevap gelmezse False."""
        socket = QLocalSocket()
        socket.connectToServer(self._name)
        if not socket.waitForConnected(1000):
            return False
        socket.write(ASK)
        socket.waitForBytesWritten(1000)
        return socket.waitForReadyRead(2000) and bytes(socket.readAll()) == OK

    def release(self) -> None:
        if self._server is not None:
            self._server.close()
            self._server = None
        if self.owner:
            self._lock.unlock()
            self.owner = False


def install(window) -> SingleInstance:
    one = SingleInstance(window)
    if not one.owner and one.ask_owner():
        raise SystemExit(0)  # pencere hiç görünmeden kapanır
    window.single_instance = one
    return one

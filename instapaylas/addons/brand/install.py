"""Paylaşım hazırla'yı stüdyoya bağlar: üst menüdeki düğme, marka, sonucun açılması, açılış ve kapanış."""
from __future__ import annotations

import json
import logging
from pathlib import Path

from PySide6.QtCore import QObject, QTimer

from ...storage import data_dir
from ..ai.cutout import CutModel
from ..ai.install import ask_leave
from ..ai.worker import Task
from ..studio.avatar import active_account
from ..studio.store import StudioStore
from .backdrop import Backdrops
from .brand_dialog import BrandDialog
from .dialog import PostDialog, sources_dir
from .kit import Brand, BrandStore

log = logging.getLogger(__name__)

NO_ACCOUNT = "varsayilan"  # daha hesap eklenmemişken
PAINTING = "Arka plan hâlâ çiziliyor. Bitince Paylaşım hazırla penceresindeki listeye konacak."
STOPPING = "Vazgeçtiğin iş birazdan durur. Sonra yeniden dene."


def _accounts() -> set[str] | None:
    """Kayıtlı hesapların kimlikleri; liste tam okunamadıysa None."""
    try:
        data = json.loads((data_dir() / "profiles.json").read_text(encoding="utf-8"))
        return {str(item["id"]) for item in data["profiles"]}
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _used_sources(store: StudioStore) -> set[Path] | None:
    try:
        return {Path(json.loads(note.read_text(encoding="utf-8"))["source"]) for note in store.root.glob("*.json")}
    except (OSError, ValueError, KeyError, TypeError):
        return None


def clean(brands: BrandStore, store: StudioStore) -> None:
    """Silinen hesapların markalarını ve kullanılmayan tasarım kaynaklarını siler; emin değilse dokunmaz."""
    accounts = _accounts()
    if accounts is not None:
        for name in brands.ids() - accounts - {NO_ACCOUNT}:
            brands.delete(name)
    used = _used_sources(store)
    if used is not None:
        for path in sources_dir().glob("*.jpg"):
            if path not in used:
                try:
                    path.unlink()
                except OSError:
                    log.warning("Kullanılmayan tasarım silinemedi: %s", path.name)


class BrandHelper(QObject):
    def __init__(self, window) -> None:
        super().__init__(window)
        self.window_ = window
        self.page = window.studio_page
        ai = getattr(window, "ai_helper", None)
        self.brands = BrandStore()
        self.store = StudioStore()
        self.cut = ai.maker.cut if ai is not None else CutModel()
        self.backdrops = Backdrops(ai.accounts if ai is not None else None)
        self.dialog: PostDialog | None = None
        self.brand_dialog: BrandDialog | None = None
        self._account = ""  # açık pencerenin hesabı
        self._leaving = False
        self._cleaning: Task | None = None

    def start(self) -> None:
        self.page.post_button.clicked.connect(self.open)
        self.page.close_guards.append(self.may_close)
        single = getattr(self.window_, "single_instance", None)
        if single is not None and not single.owner:
            self.page.post_button.show()  # temizlik programın ilk kopyasının işi
            return
        # Düğme temizlik bitince görünür: temizlik, o sırada kaydedilen görselin kaynağını silmesin.
        brands, store = self.brands, self.store
        self._cleaning = Task(lambda: clean(brands, store))
        self._cleaning.finished.connect(self._cleaned)
        self._cleaning.start()

    def _cleaned(self, _result, _error) -> None:
        self._cleaning = None
        self.page.post_button.show()

    # --- pencereler ---
    def open(self, *_) -> None:
        if self.window_._busy or self.page.rendering:
            self.page._note("Süren iş bitince yeniden dene.")
            return
        if self._account != active_account(self.window_)[0]:
            # Gizlenmiş pencere başka hesabın markasını taşıyor: kapanır, süren ücretli iş yine de tamamlanır.
            for dialog in (self.brand_dialog, self.dialog):
                if dialog is not None:
                    dialog.reject()
        for dialog in (self.brand_dialog, self.dialog):
            if dialog is not None and dialog.isHidden() and not getattr(dialog, "closed", False):
                dialog.show()  # pencere saatin yanına küçülünce gizlenmişti
                dialog.raise_()
                return
        if self.brand_dialog is not None:
            return
        if self.dialog is not None:
            if self.dialog.closed:
                self.page._note(PAINTING if self.dialog.painting else STOPPING)
            return
        self._account, label, _user = active_account(self.window_)
        brand = self.brands.get(self._account)
        if brand is None:
            self._ask_brand("" if self._account == NO_ACCOUNT else label, self.window_)
        else:
            self._open_post(brand)

    def _ask_brand(self, name: str, parent) -> None:
        d = self.brand_dialog = BrandDialog(self.brands, self._account, name, parent)
        d.saved.connect(self._brand_saved)
        d.finished.connect(self._brand_closed)
        d.open()

    def _brand_saved(self, brand: Brand) -> None:
        if self.dialog is not None:
            self.dialog.set_brand(brand)
        else:
            self._open_post(brand)

    def _brand_closed(self, _code) -> None:
        if self.brand_dialog is not None:
            self.brand_dialog.deleteLater()
            self.brand_dialog = None

    def _change_brand(self) -> None:
        if self.brand_dialog is None:
            self._ask_brand("", self.dialog)

    def _open_post(self, brand: Brand) -> None:
        s = self.page.session
        s.commit()
        photo = s.photo
        if photo is not None and Path(photo).parent == sources_dir():
            photo = None  # hazır bir tasarım açık; ürün fotoğrafı değil
        turns = s.recipe.turns if photo is not None else 0
        d = self.dialog = PostDialog(brand, self.store, self.cut, self.backdrops, photo, turns, self.window_)
        d.used.connect(self._used)
        d.failed.connect(self._failed)
        d.brand_requested.connect(self._change_brand)
        d.released.connect(self._released)
        d.open()

    def _used(self, path) -> None:
        self.page.library.refresh()
        self.page.open_path(path)
        self.page._note("Paylaşımın hazır; gönderiye ekleyebilirsin. Hikâyesini Paylaşım hazırla penceresinden "
                        "kaydet: buradaki hikâye önizlemesi yanlardan kırpar.", good=True)

    def _failed(self, text: str) -> None:
        self.page._note(text)

    def _released(self) -> None:
        d, self.dialog = self.dialog, None
        if d is not None:
            if d.painted_late:
                self.page._note("Çizilen arka plan saklandı: Paylaşım hazırla penceresindeki listede.", good=True)
            d.deleteLater()

    # --- kapanış ---
    def may_close(self) -> bool:
        paid = self.dialog is not None and self.dialog.paying
        tray = getattr(getattr(self.window_, "planner", None), "tray", None)
        if not paid or self._leaving or (tray is not None and tray.quiet_close):
            return True
        if not ask_leave(self.window_):
            return False
        self._leaving = True  # aynı kapanışta birden çok yerden sorulur; kullanıcıya bir kez
        QTimer.singleShot(0, self._forget)
        return True

    def _forget(self) -> None:
        self._leaving = False


def install(window) -> BrandHelper | None:
    if getattr(window, "studio_page", None) is None:
        return None  # stüdyo kurulamadıysa bağlanacak yer yok; ayrıca hata sayılmaz
    helper = BrandHelper(window)
    helper.start()
    window.brand_helper = helper
    return helper

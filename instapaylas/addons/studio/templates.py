"""Şablonlar: stil, ışık, kırpma oranı ve yazıyı tek tıkla uygulayan düzenler."""
from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

from ...storage import data_dir, new_id, read_json, write_json
from .edit import Recipe, Text


@dataclass(frozen=True)
class Template:
    id: str
    name: str
    recipe: Recipe
    builtin: bool = False


def _ready(tid: str, name: str, style: str, strength: int, text: str, color: str, plate: bool) -> Template:
    return Template(tid, name, Recipe(
        style=style, strength=strength,
        feed_text=Text(text, 0.5, 0.88, 0.07, color, plate),
        story_text=Text(text, 0.5, 0.78, 0.05, color, plate),
    ), True)


BUILTINS = [
    _ready("hazir-yeni-sezon", "Yeni sezon", "aydinlik", 60, "YENİ SEZON", "#FFFFFF", False),
    _ready("hazir-indirim", "İndirim", "canli", 40, "İNDİRİM", "#FFFFFF", True),
    _ready("hazir-yeni-urun", "Yeni ürün", "altin", 45, "Yeni ürün", "#1A1A22", True),
]


def apply(template: Template, current: Recipe) -> Recipe:
    """Fotoğrafa özgü olanlar (çerçevenin yeri, boyu, döndürme) elde kalır."""
    r = template.recipe
    return replace(r, turns=current.turns, story=current.story,
                   feed=replace(current.feed, ratio=r.feed.ratio))


class TemplateStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path) if path else data_dir() / "templates.json"
        raw, self.warning = read_json(self.path, [])
        self._items: list[Template] = []
        for item in raw:
            try:
                self._items.append(Template(str(item["id"]), str(item["name"]),
                                            Recipe.from_dict(item.get("recipe"))))
            except (KeyError, TypeError, AttributeError):
                continue

    def list(self) -> list[Template]:
        return BUILTINS + self._items

    def get(self, template_id: str) -> Template | None:
        return next((t for t in self.list() if t.id == template_id), None)

    def _save(self, items) -> None:
        write_json(self.path, [{"id": t.id, "name": t.name, "recipe": t.recipe.to_dict()} for t in items])
        self._items = items

    def add(self, name: str, recipe: Recipe) -> Template:
        name = " ".join(name.split())
        if not name:
            raise ValueError("Şablona bir ad ver.")
        template = Template(new_id(), name, recipe)
        self._save(self._items + [template])
        return template

    def delete(self, template_id: str) -> None:
        self._save([t for t in self._items if t.id != template_id])

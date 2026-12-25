"""Stüdyoda hazırlanan görseller: ``~/.instapaylas/studio/<id>.jpg`` ve nasıl hazırlandığı."""
from __future__ import annotations

from pathlib import Path

from ...storage import data_dir, new_id, now_iso, read_json, write_json
from .edit import Recipe, save_jpeg


class StudioStore:
    def __init__(self, root: Path | None = None) -> None:
        self.root = Path(root) if root else data_dir() / "studio"

    def add(self, image, source: Path, recipe: Recipe) -> Path:
        """Her zaman yeni dosya yazar: taslak ve geçmiş eski dosyaya bakıyor olabilir."""
        path = self.root / f"{new_id()}.jpg"
        info = path.with_suffix(".json")
        try:
            save_jpeg(image, path)
            write_json(info, {"source": str(source), "recipe": recipe.to_dict(), "created": now_iso()})
        except OSError:
            self.delete(path)
            raise
        return path

    def owns(self, path: Path) -> bool:
        return Path(path).parent == self.root

    def info(self, path: Path) -> tuple[Path, Recipe] | None:
        path = Path(path)
        if not self.owns(path):
            return None
        data, _ = read_json(path.with_suffix(".json"), {})
        source = data.get("source")
        if not isinstance(source, str) or not source:
            return None
        return Path(source), Recipe.from_dict(data.get("recipe"))

    def list(self) -> list[Path]:
        try:
            found = [(p.stat().st_mtime_ns, p.name, p) for p in self.root.glob("*.jpg")]
        except OSError:
            return []
        return [p for *_, p in sorted(found, reverse=True)]

    def delete(self, path: Path) -> None:
        if not self.owns(path):
            return
        for item in (Path(path), Path(path).with_suffix(".json")):
            try:
                item.unlink(missing_ok=True)
            except OSError:
                pass

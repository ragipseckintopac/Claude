"""Etiket grupları: sık kullanılan etiket setleri ve sabit cümleler (arayüzden bağımsız)."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from pathlib import Path

from ..captions import normalize, tr_fold
from ..storage import data_dir, new_id, read_json, write_json

_HASHTAG = re.compile(r"(?<!\w)#\w+")
EMPTY_ERROR = "Grup adı ve içeriği boş olamaz."


@dataclass
class TagGroup:
    id: str
    name: str
    text: str


def extract_tags(text: str) -> list[str]:
    return _HASHTAG.findall(text)


def merge(caption: str, group_text: str) -> tuple[str, int]:
    """Grubu açıklamanın sonuna ekler; açıklamada zaten olanları atlar.

    (yeni metin, eklenen etiket sayısı) döndürür.
    """
    seen = {tr_fold(t) for t in extract_tags(caption)}
    added = 0
    out_lines: list[str] = []
    for line in normalize(group_text).split("\n"):
        tags = extract_tags(line)
        new_tags = []
        for tag in tags:
            key = tr_fold(tag)
            if key not in seen:
                seen.add(key)
                new_tags.append(tag)
        plain = " ".join(_HASHTAG.sub(" ", line).split())
        keep_plain = bool(plain) and plain not in caption
        if not keep_plain and not new_tags:
            continue
        added += len(new_tags)
        if keep_plain and len(new_tags) == len(tags):
            out_lines.append(line.strip())
        elif keep_plain:
            dropped = {tr_fold(t) for t in tags} - {tr_fold(t) for t in new_tags}
            kept = _HASHTAG.sub(lambda m: "" if tr_fold(m.group()) in dropped else m.group(), line)
            out_lines.append(" ".join(kept.split()))
        else:
            out_lines.append(" ".join(new_tags))
    if not out_lines:
        return caption, 0
    addition = "\n".join(out_lines)
    base = caption.rstrip()
    return (base + "\n\n" + addition if base else addition), added


class TagGroupStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path) if path else data_dir() / "tag_groups.json"
        raw, self.warning = read_json(self.path, [])
        self._items: list[TagGroup] = []
        for item in raw:
            try:
                self._items.append(TagGroup(str(item["id"]), str(item["name"]), str(item["text"])))
            except (KeyError, TypeError):
                continue

    def list(self) -> list[TagGroup]:
        return list(self._items)

    @staticmethod
    def _clean(name: str, text: str) -> tuple[str, str]:
        name, text = normalize(name), normalize(text)
        if not name or not text:
            raise ValueError(EMPTY_ERROR)
        return name, text

    def _save(self, items: list[TagGroup]) -> None:
        write_json(self.path, [asdict(g) for g in items])
        self._items = items

    def add(self, name: str, text: str) -> TagGroup:
        name, text = self._clean(name, text)
        group = TagGroup(new_id(), name, text)
        self._save(self._items + [group])
        return group

    def update(self, group_id: str, name: str, text: str) -> None:
        name, text = self._clean(name, text)
        self._save([TagGroup(g.id, name, text) if g.id == group_id else g for g in self._items])

    def delete(self, group_id: str) -> None:
        self._save([g for g in self._items if g.id != group_id])

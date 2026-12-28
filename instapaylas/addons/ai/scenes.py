"""Hazır sahneler ve modele gönderilen istemler (istemler İngilizce: modeller en iyi onu anlıyor)."""
from __future__ import annotations

from dataclasses import dataclass

RATIOS = {"4:5": (1080, 1350), "1:1": (1080, 1080), "9:16": (1080, 1920)}


@dataclass(frozen=True)
class Scene:
    key: str
    name: str
    prompt: str
    backdrop: tuple[str, str] | None = None  # (duvar, zemin): hesap gerektirmeyen stüdyo fonu


SCENES: tuple[Scene, ...] = (
    Scene("krem", "Krem stüdyo", "a seamless warm cream photo studio backdrop with soft daylight",
          ("#efe6da", "#d9cbb9")),
    Scene("beyaz", "Beyaz stüdyo", "a seamless clean white photo studio backdrop with soft even light",
          ("#fbfaf8", "#e9e7e3")),
    Scene("pudra", "Pudra stüdyo", "a seamless powder pink photo studio backdrop with soft light",
          ("#f3dfdc", "#e2c4c0")),
    Scene("gri", "Gri stüdyo", "a seamless mid grey photo studio backdrop with soft directional light",
          ("#b9bab9", "#969896")),
    Scene("butik", "Butik içi", "a stylish, tidy fashion boutique interior with warm lighting, "
          "wooden details and a softly blurred background"),
    Scene("sokak", "Sokak", "a charming European city street in soft morning light with a softly blurred background"),
    Scene("doga", "Doğa", "a green meadow with trees at golden hour, softly blurred background"),
    Scene("sahil", "Sahil", "a calm sandy beach near the sea at sunset, softly blurred background"),
    Scene("yilbasi", "Yılbaşı", "a cosy festive room with a decorated Christmas tree, warm fairy lights "
          "and a softly blurred background"),
)


def edit_prompt(scene: Scene, note: str = "") -> str:
    """Fotoğraf da gönderilen istek: yalnızca sahne değişir."""
    text = (
        f"Place the clothing or product from the photo in {scene.prompt}, as a professional fashion "
        "advertising photo for Instagram. Keep the product exactly as it is: same color, pattern, fabric, "
        "cut, buttons, seams and labels. If a person is wearing it, keep the same face, body, skin, hair and "
        "pose. Change only the background, the lighting and the shadows so that everything looks natural. "
        "Remove hangers, clutter and price tags around the product. Add no text, no logo, no watermark "
        "and no extra products."
    )
    note = " ".join(note.split())
    return f"{text} Additional request from the shop owner: {note}" if note else text


def empty_prompt(scene: Scene) -> str:
    """Yalnızca boş sahne: ürün üstüne bilgisayarda yerleştirilir."""
    return (f"Empty background photo of {scene.prompt}. Eye-level view, open space and clear floor in the "
            "centre for a product. No people, no mannequin, no clothes in the centre, no text, no logo.")

"""Offline Image Studio workflow and visual review. No cloud requests are made."""

from __future__ import annotations

import argparse
import io
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
if "--native" not in sys.argv:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image, ImageDraw, ImageFont  # noqa: E402
from PySide6.QtCore import QPointF, QRectF  # noqa: E402
from PySide6.QtGui import QFontDatabase  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app.config import AppPaths  # noqa: E402
from app.context import AppContext  # noqa: E402
from app.core.secrets import InMemoryBackend, SecretStore  # noqa: E402
from app.core.settings_store import SettingsStore  # noqa: E402
from app.ui.main_window import MainWindow  # noqa: E402
from app.ui.theme import apply_theme  # noqa: E402


def reference_image(label, shirt="#e99a2f", hair=False):
    image = Image.new("RGB", (960, 960), "#d7e5e8")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((70, 70, 890, 890), 40, fill="#285c7a")
    draw.rounded_rectangle((100, 100, 860, 600), 30, fill="#b8d2df")
    draw.rectangle((100, 480, 860, 600), fill="#7a9e80")
    draw.rounded_rectangle((200, 380, 760, 860), 40, fill=shirt)
    draw.ellipse((295, 190, 665, 550), fill="#efbd91", outline="#c38c65", width=5)
    if hair:
        draw.pieslice((285, 160, 680, 510), 180, 360, fill="#4b3830")
    draw.line((355, 325, 420, 310), fill="#382d2a", width=13)
    draw.line((540, 310, 605, 325), fill="#382d2a", width=13)
    draw.ellipse((380, 350, 405, 380), fill="#252b30")
    draw.ellipse((555, 350, 580, 380), fill="#252b30")
    draw.arc((405, 410, 555, 490), 180, 350, fill="#6f453d", width=9)
    font_path = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "segoeuib.ttf"
    font = ImageFont.truetype(str(font_path), 38) if font_path.exists() else ImageFont.load_default()
    draw.text((110, 810), label, fill="white", font=font)
    data = io.BytesIO()
    image.save(data, "PNG")
    return data.getvalue()


def wait_for(predicate):
    for _ in range(500):
        QApplication.processEvents()
        if predicate():
            return
        QTest.qWait(10)
    raise TimeoutError("Image Studio review did not finish")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--native", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    if not QFontDatabase.families() and sys.platform == "win32":
        for name in ("segoeui.ttf", "segoeuib.ttf", "consola.ttf"):
            QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts" / name))
    apply_theme(app)
    with tempfile.TemporaryDirectory() as temp:
        paths = AppPaths(Path(temp) / "config", Path(temp) / "workspace")
        ctx = AppContext(paths, SettingsStore(paths.settings_file), SecretStore(InMemoryBackend()))
        series = ctx.repos.series.create("Bob & Anna", style_prompt="Clean cartoon comedy, stable identities.")
        bob = ctx.repos.characters.create("Bob", series.id, description="Bald man, orange shirt", default_outfit="orange shirt")
        anna = ctx.repos.characters.create("Anna", series.id, description="Brown hair, blue cardigan")
        source = ctx.store.save_image_bytes(reference_image("BOB / APPROVED REFERENCE"), "character", bob.id,
                                            title="Bob — master", provider="import")
        other = ctx.store.save_image_bytes(reference_image("ANNA / APPROVED REFERENCE", "#4282aa", True),
                                           "character", anna.id, title="Anna — master", provider="import")
        ctx.generation_service().approve_asset_as_master("character", bob.id, source.id)
        ctx.generation_service().approve_asset_as_master("character", anna.id, other.id)
        original = ctx.store.absolute_path(source.relative_path).read_bytes()
        window = MainWindow(ctx)
        window.resize(1600, 1000)
        window.show()
        window._open_image_studio("character", bob.id, source.id)
        page = window.pages["image"]
        page.controls.instruction.setPlainText("Άλλαξε μόνο την έκφραση. Κράτησε πρόσωπο, ρούχα και φόντο.")
        page.controls.size.setCurrentIndex(page.controls.size.findData("512x512"))
        app.processEvents()
        page.tools.tool.setCurrentIndex(page.tools.tool.findData("brush"))
        page.tools.brush_size.setValue(115)
        page.canvas.paint_segment(QPointF(400, 435), QPointF(560, 435))

        def screenshot(name):
            app.processEvents()
            window.grab().save(str(args.output / name))

        screenshot("image-mask.png")
        page.controls.provider.setCurrentIndex(page.controls.provider.findData("gemini"))
        assert page.canvas.has_mask and not page.controls.run_button.isEnabled()
        screenshot("image-unsupported-mask.png")
        page.controls.provider.setCurrentIndex(page.controls.provider.findData("mock"))
        page.controls.run_button.click()
        wait_for(lambda: not page._busy and page.result_id != source.id)
        edited_id = page.result_id
        page.canvas.clear_mask()
        screenshot("image-compare.png")
        page.right_tabs.setCurrentIndex(1)
        screenshot("image-references.png")
        page.right_tabs.setCurrentIndex(2)
        screenshot("image-history.png")
        page.right_tabs.setCurrentIndex(0)
        page.use_source_button.click()
        page.controls.mode.setCurrentIndex(page.controls.mode.findData("crop"))
        page.canvas.set_crop(QRectF(230, 160, 500, 650))
        screenshot("image-crop.png")
        page.controls.run_button.click()
        wait_for(lambda: not page._busy and page.result_id != edited_id)
        page.focus_button.click()
        screenshot("image-focus.png")
        assert ctx.store.absolute_path(source.relative_path).read_bytes() == original
        assert ctx.repos.references.find_master("character", bob.id).asset_id == source.id
        assert ctx.close()
        window.close()
        app.processEvents()
    print(f"Image Studio UI review OK ({'native' if args.native else 'offscreen'}): {args.output}")


if __name__ == "__main__":
    main()

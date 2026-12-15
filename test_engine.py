import io
import subprocess
import sys
import unittest
from PIL import Image, ImageDraw, ImageFont

from engine import bands, filter_hints, layout, recognize, warning


class CodeSnapTests(unittest.TestCase):
    def test_pipe(self):
        image = Image.new("RGB", (380, 72), "white")
        font = ImageFont.truetype("DejaVuSansMono.ttf", 28)
        ImageDraw.Draw(image).text((15, 12), "return data", font=font, fill="black")
        data = io.BytesIO()
        image.save(data, "PNG")
        result = subprocess.check_output(
            [sys.executable, "engine.py"], input=data.getvalue(), timeout=20
        )
        self.assertEqual(result.decode().strip(), "return data")

    def test_blank(self):
        self.assertEqual(recognize(Image.new("L", (260, 130), 255)), "")

    def test_layout(self):
        rows = [[(0, 10, 57, 14, "broken")],
                [(40, 30, 57, 14, "return"), (110, 30, 7, 14, "{")],
                [(80, 70, 37, 14, "a!=b")]]
        self.assertEqual(layout(rows), "broken\n    return {\n\n        a!=b")

    def test_no_autocomplete(self):
        self.assertEqual(layout([[(0, 0, 50, 12, "value=(")]]), "value=(")

    def test_ast(self):
        self.assertIn("2", warning("def run():\n    with lock:"))
        self.assertEqual(warning("x = 1 / 0"), "")
        self.assertEqual(warning("services:\n  db:"), "")

    def test_bands(self):
        image = Image.new("L", (90, 60), 0)
        draw = ImageDraw.Draw(image)
        draw.line((2, 0, 2, 59), fill=255)
        for y in (10, 32):
            draw.rectangle((20, y, 65, y+5), fill=255)
        self.assertEqual(bands(image), [(10, 16), (32, 38)])

    def test_comment(self):
        row = [(0, 0, 20, 10, "#"), (75, 0, 20, 10, "Use"),
               (100, 0, 40, 10, "annotations"), (150, 0, 30, 10, "Convert"),
               (200, 0, 5, 10, "X")]
        lines = [row.copy(), row.copy()]
        filter_hints(Image.new("RGB", (90, 30), "orange"), lines)
        self.assertEqual(lines, [row, row])

class ProseTests(unittest.TestCase):
    def test_russian_without_quotes(self):
        image = Image.new("RGB", (580, 72), "#101418")
        font = ImageFont.truetype("DejaVuSans.ttf", 24)
        ImageDraw.Draw(image).text((12, 12), "Пример текста на русском языке", font=font, fill="white")
        self.assertEqual(recognize(image).strip(), "Пример текста на русском языке")

    def test_code_stays_on_code_path(self):
        from engine import russian_text
        self.assertIsNone(russian_text(None, "def count(items):\n    return len(items)"))

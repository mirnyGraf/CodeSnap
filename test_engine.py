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

class GlyphTests(unittest.TestCase):
    def test_digits_stay_digits(self):
        from engine import code_details
        font = ImageFont.truetype("DejaVuSansMono.ttf", 42)
        image = Image.new("L", (540, 70), 255)
        ImageDraw.Draw(image).text((0, 0), "11m", 0, font=font, anchor="lt")
        rows = [[(0,0,75,35,"11m"), (105,0,295,35,"sample_value")]]
        base = ["11m sample_value"]
        code_details(base, rows, image)
        self.assertEqual(base, ["11m sample_value"])

    def test_no_ink_no_replacement(self):
        from engine import code_details
        for token in ("Ulm", "11m", "Llm", "get_11m"):
            base = [token]
            code_details(base, [[(0,0,310,36,"sample_value")]], Image.new("L",(420,55),255))
            self.assertEqual(base,[token])

    def test_flag_and_right_foot(self):
        from engine import code_details
        image = Image.new("L", (380, 50), 255)
        draw = ImageDraw.Draw(image)
        for x in (0,25):
            draw.rectangle((x+1, 0, x+13, 4), 0)
            draw.rectangle((x+9, 0, x+13, 34), 0)
            draw.rectangle((x+9, 30, x+21, 34), 0)
        for token in ("Ulm", "11m", "Llm"):
            base = [token+" sample_value"]
            code_details(base, [[(0,0,75,35,token), (105,0,292,35,"sample_value")]], image)
            self.assertEqual(base, ["llm sample_value"])

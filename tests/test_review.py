"""Test the portable example with the Python standard library only."""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "skills/course-review/scripts/build_review.py"


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        shutil.copytree(ROOT / "examples/weighted-mean", self.path / "input")
        self.src = self.path / "input/notes.json"
        self.notes = json.loads(self.src.read_text(encoding="utf-8"))
        self.pages = self.notes["sections"][0]["teaching_pages"]

    def render(self, valid=True):
        self.src.write_text(json.dumps(self.notes, ensure_ascii=False), encoding="utf-8")
        out = self.path / "result/index.html"
        twin = self.path / "mirror.html"
        res = subprocess.run(
            [sys.executable, "-X", "utf8", str(BUILD), str(self.src),
             "--output", str(out), "--mirror", str(twin)],
            capture_output=True, encoding="utf-8",
        )
        if not valid:
            self.assertNotEqual(res.returncode, 0)
            self.assertFalse(out.exists())
            return
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(out.read_bytes(), twin.read_bytes())
        return out.read_text(encoding="utf-8")

    def test_bilingual_content_and_anchors(self):
        doc = self.render()
        content = unescape(re.sub("<[^>]*>", "", doc))
        for page in self.pages:
            for pair in page["lines"]:
                for text in pair:
                    self.assertIn(text, content)
        self.assertEqual(doc.count('src="data:image/svg+xml;base64,'), 2)
        self.assertNotIn(str(self.path), doc)
        self.assertIn('href="#combine-r2"', doc)
        self.assertIn('href="#change-count"', doc)
        self.assertIn('<details class="answer">', doc)
        self.assertNotIn('<details open', doc)
        self.assertLess(doc.index('id="combine-r3"'), doc.index("15 秒这个数"))
        for href in re.findall('href="#([^"]+)"', doc):
            self.assertEqual(doc.count(f'id="{href}"'), 1, href)

    def test_unmarked_content_and_escaping(self):
        raw = '<img src="x" onerror="alert(1)">'
        self.pages[0]["lines"].append([raw, "纯文本"])
        self.pages[0]["focus"] = []
        doc = self.render()
        self.assertNotIn(raw, doc)
        self.assertIn("&lt;img", doc)
        self.assertIn("Each dot represents one observation.", doc)

    def test_old_sections_without_pages(self):
        self.notes["sections"] = [{"id":"start","heading":"Overview","body":["Plain notes."]}]
        self.assertIn("Plain notes.", self.render())

    def test_invalid_question_reference(self):
        self.pages[1]["questions"][0]["rows"] = [999]
        self.render(valid=False)

    def test_repeated_section_id(self):
        self.notes["sections"].append({"id":"mean","heading":"Second","body":[]})
        self.render(valid=False)


if __name__ == "__main__":
    unittest.main()

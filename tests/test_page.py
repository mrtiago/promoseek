import json
import shutil
import subprocess
import unittest
from pathlib import Path

PAGE = Path(__file__).parent.parent / "templates" / "index.html"


@unittest.skipUnless(shutil.which("node"), "Node.js is needed to run the page's code")
class FormatMessageTest(unittest.TestCase):
    def format(self, text):
        page = PAGE.read_text(encoding="utf-8")
        code = page[page.index("function esc("):page.index("async function api(")]
        script = f"{code}\nprocess.stdout.write(formatMessage({json.dumps(text)}))"
        return subprocess.run(["node", "-"], input=script, capture_output=True,
                              encoding="utf-8", check=True).stdout

    def test_hostile_post_stays_text(self):
        self.assertEqual(self.format("<img src=x onerror='a()'>"),
                         "&#60;img src=x onerror=&#39;a()&#39;&#62;")
        html = self.format('https://a.com/"onmouseover="a() javascript:a()')
        self.assertIn('href="https://a.com/"', html)
        self.assertEqual(html.count('"'), 6)  # only the quotes of our own three attributes
        self.assertEqual(html.count("<a "), 1)

    def test_links_leave_out_what_follows_them(self):
        for text in ("Veja https://a.com/x?p=1_2.", "https://a.com/x?p=1_2, corre", "__https://a.com/x?p=1_2__",
                     "**https://a.com/x?p=1_2**", "[Comprar](https://a.com/x?p=1_2)", "https://a.com/x?p=1_2"):
            with self.subTest(text):
                self.assertIn('href="https://a.com/x?p=1_2"', self.format(text))

    def test_removes_style_marks(self):
        self.assertEqual(self.format("De ~~R$ 100~~ por **R$ 50**"), "De R$ 100 por R$ 50")


if __name__ == "__main__":
    unittest.main()

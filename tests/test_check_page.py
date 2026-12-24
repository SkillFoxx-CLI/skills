import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/markirovka-reklamy/scripts"))
from check_page import check_page, main  # noqa: E402

MARK = "<p><span>Реклама</span> <span>ООО «Ромашка»</span></p>"
LINK = '<p>Сервис <a href="https://www.example.com/?erid=2Vtzq8AbCd12" rel="sponsored nofollow">Ромашка</a></p>'


def codes(html, domain="example.com"):
    return [[f["code"] for f in x["findings"]] for x in check_page(html, domain)]


class CheckPage(unittest.TestCase):
    def test_complete(self):
        self.assertEqual(codes(MARK + LINK), [[]])

    def test_nothing_marked(self):
        self.assertEqual(codes('<a href="https://example.com">Сайт</a>'), [["label", "advertiser", "erid", "rel"]])

    def test_menu_item_is_not_label(self):
        self.assertIn("label", codes('<nav><a href="/placement">Реклама</a></nav><p>ООО «А»</p>' + LINK)[0])

    def test_hidden_label(self):
        for h in ('<div hidden>', '<div style="display: none">', '<div style="opacity:0">'):
            self.assertIn("label", codes(h + MARK + "</div>" + LINK)[0], h)

    def test_half_opacity_is_visible(self):
        self.assertEqual(codes('<div style="opacity:0.7">' + MARK + "</div>" + LINK), [[]])

    def test_far_label(self):
        self.assertIn("label", codes(MARK + "<p>" + "слово " * 300 + "</p>" + LINK)[0])

    def test_hidden_block_with_void_tags(self):
        self.assertEqual(codes('<div hidden><br><img src="a.png"></div>' + MARK + LINK), [[]])

    def test_nofollow_only_is_warning(self):
        got = check_page(MARK + LINK.replace("sponsored nofollow", "nofollow"), "example.com")
        self.assertEqual([(f["code"], f["level"]) for f in got[0]["findings"]], [("rel", "warning")])

    def test_different_erid(self):
        self.assertEqual(codes(MARK + "<p>erid: 2VtzqOther34</p>" + LINK), [["erid"]])

    def test_placeholder(self):
        self.assertEqual(codes(MARK + LINK.replace("2Vtzq8AbCd12", "XXXXXXXX")), [["erid"]])

    def test_other_domains_ignored(self):
        self.assertEqual(codes('<a href="https://notexample.com">x</a><a href="/a">y</a>'), [])

    def test_missing_file(self):
        self.assertEqual(main(["/no/such.html", "--advertiser", "example.com"]), 2)


if __name__ == "__main__":
    unittest.main()

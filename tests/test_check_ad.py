import datetime as dt
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/markirovka-reklamy/scripts"))
from check_ad import check, inn_ok, main  # noqa: E402

DAY = dt.date(2027, 1, 15)
# ИНН с верной контрольной суммой, собран для теста
GOOD = "Скидки на чайники.\nРеклама. ООО «Ромашка», ИНН 1234567894. erid: 2Vtzq8AbCd12"


def codes(text, platform="vk", date=DAY, level="error"):
    return [x["code"] for x in check(text, platform, date) if x["level"] == level]


class CheckAd(unittest.TestCase):
    def test_complete(self):
        self.assertEqual(check(GOOD, "vk", DAY), [])

    def test_empty_markup(self):
        self.assertEqual(codes("Купите чайник"), ["label", "advertiser", "erid"])

    def test_word_in_sentence_is_not_label(self):
        self.assertIn("label", codes("Наша реклама вышла вчера. ООО «Ромашка» erid: 2Vtzq8AbCd12"))

    def test_label_forms(self):
        for s in ("Реклама", "реклама.", "(Реклама)", "РЕКЛАМА | ООО", "Текст поста\nРеклама, 0+", "На правах рекламы"):
            self.assertNotIn("label", codes(s), s)

    def test_erid_in_link(self):
        self.assertEqual(codes("Реклама. ИП Иванов Иван\nhttps://a.ru/?utm=1&erid=2Vtzq8AbCd12&x=2"), [])

    def test_erid_at_sentence_end(self):
        self.assertEqual(codes("Реклама. ООО «А». erid 2Vtzq8AbCd12."), [])

    def test_erid_placeholders(self):
        for v in ("[erid от ОРД]", "XXXXXXXX", "токен", "12345678", "abc"):
            self.assertIn("erid", codes(f"Реклама. ООО «А». erid: {v}"), v)

    def test_erid_without_value(self):
        self.assertIn("erid", codes("Реклама. ООО «А». erid:"))

    def test_two_erids_warn(self):
        self.assertIn("erid", codes(GOOD + "\nerid: 2VtzqOther34", level="warning"))

    def test_bad_inn(self):
        self.assertEqual(codes(GOOD.replace("1234567894", "1234567890")), ["inn"])
        self.assertEqual(codes(GOOD.replace("1234567894", "123")), ["inn"])

    def test_inn_sum(self):
        self.assertTrue(inn_ok("1234567894"))
        self.assertTrue(inn_ok("123456789047"))
        for v in ("0000000000", "123456789048", "", "12345"):
            self.assertFalse(inn_ok(v), v)

    def test_platform_dates(self):
        for p in ("telegram", "youtube"):
            self.assertEqual(codes(GOOD, p, dt.date(2027, 1, 1)), ["platform"])
            self.assertEqual(codes(GOOD, p, dt.date(2026, 12, 31)), [])
            self.assertEqual(codes(GOOD, p, dt.date(2026, 12, 31), "warning"), ["platform"])

    def test_restricted(self):
        self.assertEqual(codes(GOOD, "instagram", dt.date(2026, 12, 1)), ["platform"])

    def test_no_grace_period(self):
        for p in ("facebook", "whatsapp", "vpn"):
            self.assertEqual(codes(GOOD, p, dt.date(2026, 12, 24)), ["platform"], p)

    def test_unclear_platform_warns(self):
        self.assertEqual(codes(GOOD, "linkedin"), [])
        self.assertEqual(codes(GOOD, "linkedin", level="warning"), ["platform"])

    def test_test_token_warns(self):
        self.assertEqual(codes(GOOD.replace("2Vtzq8AbCd12", "2VtzqTestAb12"), level="warning"), ["erid"])

    def test_superlative_warns(self):
        for s in ("Лучшие чайники", "Самый быстрый", "Школа № 1"):
            self.assertIn("claim", codes(s + "\n" + GOOD, level="warning"), s)
        self.assertNotIn("claim", codes("Дом № 12, стало лучше\n" + GOOD, level="warning"))

    def test_bad_launch(self):
        self.assertEqual(main(["/no/such/file"]), 2)


if __name__ == "__main__":
    unittest.main()

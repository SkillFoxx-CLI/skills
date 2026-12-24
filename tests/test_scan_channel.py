import json
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/markirovka-reklamy/scripts"))
from scan_channel import full_text, main, scan  # noqa: E402


def post(i, text, **extra):
    return {"id": i, "type": "message", "date": "2026-11-10T12:00:00", "text": text, **extra}


DATA = {"messages": [
    {"id": 1, "type": "service", "action": "pin_message", "text": ""},
    post(2, "Обновили расписание на неделю"),
    post(3, "Новый сервис.\nРеклама. ООО «А»"),
    post(4, ["Смотрите ", {"type": "text_link", "text": "здесь", "href": "https://a.ru/?erid=2Vtzq8AbCd12"}]),
    post(5, "Чайники со скидкой, промокод TEA10"),
    post(6, "Подробности", inline_bot_buttons=[[{"type": "url", "text": "Купить", "data": "https://a.ru/?ref=77"}]]),
    post(7, "Как устроена реклама в поиске: разбор"),
]}


class ScanChannel(unittest.TestCase):
    def test_groups(self):
        got = {x["id"]: x["group"] for x in scan(DATA)}
        self.assertEqual(got, {3: "реклама с пометкой", 4: "реклама с пометкой",
                               5: "проверить вручную", 6: "проверить вручную"})

    def test_link(self):
        self.assertEqual(scan(DATA, "@kanal")[0]["link"], "https://t.me/kanal/3")
        self.assertEqual(scan(DATA)[0]["link"], "")

    def test_hidden_link_in_text(self):
        self.assertIn("erid=2Vtzq8AbCd12", full_text(DATA["messages"][3]))

    def test_files(self):
        with tempfile.TemporaryDirectory() as d:
            src, out = pathlib.Path(d, "result.json"), pathlib.Path(d, "out.csv")
            src.write_text(json.dumps({"messages": [post(1, "=1+1 промокод")]}), encoding="utf-8")
            self.assertEqual(main([str(src), "--csv", str(out), "--json"]), 0)
            self.assertIn("'=1+1", out.read_text(encoding="utf-8-sig"))
            src.write_text('{"chats": {}}', encoding="utf-8")
            self.assertEqual(main([str(src)]), 2)
            src.write_text("не json", encoding="utf-8")
            self.assertEqual(main([str(src)]), 2)


if __name__ == "__main__":
    unittest.main()

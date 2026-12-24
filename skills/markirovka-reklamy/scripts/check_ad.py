#!/usr/bin/env python3
"""Проверка формы интернет-рекламы: пометка, рекламодатель, erid, ИНН, площадка.

Не решает, является ли текст рекламой, и не сверяет токен с реестром.
Только стандартная библиотека, в сеть не ходит.
Коды выхода: 0 — ошибок нет, 1 — есть ошибки, 2 — неверный запуск.
"""
import argparse
import datetime as dt
import json
import re
import sys

BAN_FROM = dt.date(2027, 1, 1)
# С этой даты ФАС не допускает рекламу (разъяснение от 14.12.2026)
FAS_NAMED = {"telegram": "Telegram", "youtube": "YouTube"}
# ФАС назвала площадку в марте 2026 года, переходного периода для нее не было
RESTRICTED = {
    "instagram": "Instagram",
    "facebook": "Facebook",
    "whatsapp": "WhatsApp",
    "vpn": "VPN-сервис",
}
# ФАС в прочитанных разъяснениях не называла, но доступ в России ограничен или под вопросом
UNCLEAR = {
    "threads": "Threads",
    "x": "X",
    "linkedin": "LinkedIn",
    "discord": "Discord",
    "viber": "Viber",
    "signal": "Signal",
}
PLATFORMS = [*FAS_NAMED, *RESTRICTED, *UNCLEAR, "vk", "dzen", "site", "other"]

LABEL = re.compile(r"(?:^|[\n.!?(\[|])[ \t]*(?:на правах рекламы|реклама)[ \t]*(?=$|[\n.,:;)\]|])", re.I)
ERID = re.compile(r"\berid\b[ \t]*[:=\-–—]?[ \t]*(\[[^\]\n]*\]|[^\s&#<>\"'),;]+)?", re.I)
TOKEN = re.compile(r"^[A-Za-z0-9_-]{8,}$")
PLACEHOLDER = re.compile(r"^(x+|0+|1+|test\w*|token\w*|your\w*|example\w*|todo|12345\w*)$", re.I)
BEST = re.compile(r"\b(?:лучш(?:ий|ая|ее|ие|его|ей|их)|сам(?:ый|ая|ое|ые)|единственн\w+|номер один)\b|№[ \t]?1\b", re.I)
INN = re.compile(r"\bИНН\b[ \t]*[:№]?[ \t]*(\d+)", re.I)
COMPANY = re.compile(
    r"(?:\b(?:ООО|АО|ПАО|ЗАО|АНО)\b[ \t]*[«\"“][^»\"”\n]+[»\"”]"
    r"|\b(?:ИП|самозанят\w+)[ \t]+[А-ЯЁ][а-яё-]+(?:[ \t]+[А-ЯЁ][а-яё.-]*)*"
    r"|\bРекламодатель[ \t]*:[ \t]*(?!\[)\S+)"
)


def inn_ok(value):
    """Контрольная сумма ИНН: 10 цифр у компании, 12 у ИП и граждан."""
    if not value.isdigit() or len(value) not in (10, 12) or len(set(value)) == 1:
        return False
    d = [int(c) for c in value]

    def control(weights):
        return sum(w * x for w, x in zip(weights, d)) % 11 % 10

    if len(d) == 10:
        return control((2, 4, 10, 3, 5, 9, 4, 6, 8)) == d[9]
    return (
        control((7, 2, 4, 10, 3, 5, 9, 4, 6, 8)) == d[10]
        and control((3, 7, 2, 4, 10, 3, 5, 9, 4, 6, 8)) == d[11]
    )


def check(text, platform="other", date=None):
    date = date or dt.date.today()
    found = []

    def add(level, code, message, norm=""):
        found.append({"level": level, "code": code, "message": message, "norm": norm})

    if platform in FAS_NAMED:
        name = FAS_NAMED[platform]
        if date >= BAN_FROM:
            add("error", "platform", f"{name}: с 01.01.2027 реклама не допускается, erid этого не меняет",
                "ч. 10.7 ст. 5 закона № 38-ФЗ, разъяснение ФАС от 14.12.2026")
        else:
            add("warning", "platform", f"{name}: переходный период заканчивается 31.12.2026",
                "разъяснение ФАС от 14.12.2026")
    elif platform in RESTRICTED:
        add("error", "platform", f"{RESTRICTED[platform]}: реклама запрещена уже сейчас, переходного периода нет",
            "ч. 10.7 ст. 5 закона № 38-ФЗ, разъяснения ФАС от 10 и 25.03.2026")
    elif platform in UNCLEAR:
        add("warning", "platform", f"{UNCLEAR[platform]}: проверьте, ограничен ли доступ в России. Если да, реклама запрещена",
            "ч. 10.7 ст. 5 закона № 38-ФЗ")

    if not LABEL.search(text):
        add("error", "label", "Нет отдельной пометки «Реклама»", "ч. 16 ст. 18.1 закона № 38-ФЗ")

    inns = INN.findall(text)
    if not COMPANY.search(text) and not inns:
        add("error", "advertiser",
            "Не найден рекламодатель. Если вместо него дана страница со сведениями, проверьте ее вручную",
            "ч. 16 ст. 18.1 закона № 38-ФЗ")
    for value in inns:
        if not inn_ok(value):
            add("error", "inn", f"ИНН {value} не проходит проверку контрольной суммы")

    tokens = [t.rstrip(".") for t in ERID.findall(text)]
    tokens = [t for t in tokens if t]
    if not tokens:
        add("error", "erid", "Нет erid", "ч. 17 ст. 18.1 закона № 38-ФЗ")
    else:
        for value in sorted(set(tokens)):
            if not TOKEN.match(value) or PLACEHOLDER.match(value):
                add("error", "erid", f"Вместо erid заглушка или неверная запись: {value}",
                    "ч. 17 ст. 18.1 закона № 38-ФЗ")
            elif "test" in value.lower():
                add("warning", "erid", f"Токен похож на тестовый: {value}")
        if len(set(tokens)) > 1:
            add("warning", "erid", "В тексте разные erid, проверьте, что каждый относится к своей рекламе")

    best = BEST.search(text)
    if best:
        add("warning", "claim", f"Превосходство «{best.group()}» нужно подтвердить фактами или убрать",
            "п. 1 ч. 3 ст. 5 закона № 38-ФЗ")

    return found


def main(argv=None):
    p = argparse.ArgumentParser(description="Проверка оформления интернет-рекламы")
    p.add_argument("file", help="файл с текстом или - для чтения со входа")
    p.add_argument("--platform", choices=PLATFORMS, default="other")
    p.add_argument("--date", help="дата публикации ГГГГ-ММ-ДД, по умолчанию сегодня")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    try:
        date = dt.date.fromisoformat(a.date) if a.date else dt.date.today()
        if a.file == "-":
            text = sys.stdin.read()
        else:
            with open(a.file, encoding="utf-8-sig") as f:
                text = f.read()
    except (OSError, ValueError) as e:
        print(f"Не удалось запустить проверку: {e}", file=sys.stderr)
        return 2
    if not text.strip():
        print("Текст пустой", file=sys.stderr)
        return 2

    found = check(text, a.platform, date)
    errors = sum(x["level"] == "error" for x in found)
    if a.json:
        print(json.dumps({"ok": not errors, "date": str(date), "platform": a.platform, "findings": found},
                         ensure_ascii=False, indent=2))
    else:
        for x in found:
            kind = "Ошибка" if x["level"] == "error" else "Внимание"
            print(f"{kind}: {x['message']}" + (f" ({x['norm']})" if x["norm"] else ""))
        if not errors:
            print("По форме ошибок нет. Токен в реестре скрипт не проверяет.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())

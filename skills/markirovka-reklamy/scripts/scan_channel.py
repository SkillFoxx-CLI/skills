#!/usr/bin/env python3
"""Поиск рекламных постов в выгрузке Telegram-канала (result.json).

Выгрузка: Telegram Desktop, меню канала, «Экспорт истории чата», формат JSON.
Файл читается локально, в сеть скрипт не ходит и ничего не удаляет.
Коды выхода: 0 — проверка выполнена, 2 — неверный запуск.
"""
import argparse
import csv
import json
import re
import sys

from check_ad import ERID, LABEL

SURE = [
    ("пометка «Реклама»", LABEL),
    ("erid", ERID),
]
LIKELY = [
    ("промокод", re.compile(r"\bпромокод", re.I)),
    ("партнерская ссылка", re.compile(r"[?&](?:ref|referral|partner|aff|aff_id|clid|subid)=", re.I)),
    ("слова о партнерстве", re.compile(r"\b(?:партн[её]рск\w+|спонсор\w*|при поддержке|совместно с)\b", re.I)),
    ("скидка подписчикам", re.compile(r"скидк\w*[^.\n]{0,40}(?:подписчик|по коду|по ссылке)", re.I)),
]


def full_text(message):
    """Текст поста вместе с адресами ссылок, спрятанных под словами."""
    parts = message.get("text", "")
    if isinstance(parts, str):
        parts = [parts]
    body, links = [], []
    for part in parts:
        if isinstance(part, str):
            body.append(part)
        elif isinstance(part, dict):
            body.append(str(part.get("text", "")))
            if part.get("href"):
                links.append(str(part["href"]))
    for row in message.get("inline_bot_buttons") or []:
        for button in row:
            if button.get("type") == "url":
                links.append(str(button.get("data", "")))
    return "".join(body) + ("\n" + "\n".join(links) if links else "")


def scan(data, channel=""):
    found = []
    for m in data["messages"]:
        if m.get("type") != "message":
            continue
        text = full_text(m)
        sure = [name for name, rx in SURE if rx.search(text)]
        likely = [name for name, rx in LIKELY if rx.search(text)]
        if not sure and not likely:
            continue
        found.append({
            "id": m.get("id"),
            "date": str(m.get("date", ""))[:10],
            "group": "реклама с пометкой" if sure else "проверить вручную",
            "signs": sure + likely,
            "link": f"https://t.me/{channel.lstrip('@')}/{m.get('id')}" if channel else "",
            "preview": " ".join(text.split())[:100],
        })
    return found


def main(argv=None):
    p = argparse.ArgumentParser(description="Рекламные посты в выгрузке Telegram-канала")
    p.add_argument("file", help="result.json из выгрузки")
    p.add_argument("--channel", default="", help="имя открытого канала для ссылок на посты")
    p.add_argument("--json", action="store_true")
    p.add_argument("--csv", help="сохранить список в таблицу")
    a = p.parse_args(argv)
    try:
        with open(a.file, encoding="utf-8-sig") as f:
            data = json.load(f)
        if not isinstance(data, dict) or not isinstance(data.get("messages"), list):
            raise ValueError("в файле нет списка messages, нужна выгрузка одного канала в JSON")
        found = scan(data, a.channel)
        if a.csv:
            with open(a.csv, "w", encoding="utf-8-sig", newline="") as f:
                w = csv.writer(f, delimiter=";")
                w.writerow(["Номер", "Дата", "Группа", "Признаки", "Ссылка", "Начало текста"])
                for x in found:
                    row = [x["id"], x["date"], x["group"], ", ".join(x["signs"]), x["link"], x["preview"]]
                    # Апостроф не дает таблице выполнить текст поста как формулу
                    w.writerow(["'" + v if isinstance(v, str) and v[:1] in "=+-@" and v else v for v in row])
    except (OSError, ValueError) as e:
        print(f"Не удалось прочитать выгрузку: {e}", file=sys.stderr)
        return 2

    if a.json:
        print(json.dumps(found, ensure_ascii=False, indent=2))
        return 0
    total = sum(m.get("type") == "message" for m in data["messages"])
    print(f"Постов: {total}. С признаками рекламы: {len(found)}.")
    for group in ("реклама с пометкой", "проверить вручную"):
        rows = [x for x in found if x["group"] == group]
        if rows:
            print(f"\n{group.capitalize()}: {len(rows)}")
            for x in rows:
                print(f"{x['date']} {x['link'] or 'пост ' + str(x['id'])} ({', '.join(x['signs'])}): {x['preview']}")
    print("\nСкрытую рекламу без этих признаков скрипт не найдет.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

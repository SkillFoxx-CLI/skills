#!/usr/bin/env python3
"""Проверка рекламных ссылок на сохраненной странице сайта.

Для каждой ссылки на рекламодателя смотрит пометку рядом, rel и erid.
Внешние стили и скрипты не выполняет, в сеть не ходит.
Коды выхода: 0 — ошибок нет, 1 — есть ошибки, 2 — неверный запуск.
"""
import argparse
import json
import re
import sys
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlsplit

from check_ad import COMPANY, ERID, INN, LABEL, PLACEHOLDER, TOKEN

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
SKIP = {"script", "style", "template", "noscript", "title", "svg"}
HIDDEN = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden|opacity\s*:\s*0(?:\.0+)?\s*(?:;|$)|font-size\s*:\s*0", re.I)
NEAR = 700  # знаков видимого текста до и после ссылки


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.parts, self.size, self.links = [], [], 0, []

    def put(self, s):
        self.parts.append(s)
        self.size += len(s)

    def hidden(self):
        return any(h for _, h in self.stack)

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        if tag not in VOID:
            hide = tag in SKIP or "hidden" in a or bool(HIDDEN.search(a.get("style", "")))
            self.stack.append((tag, hide))
        self.put("\n")
        if tag == "a" and a.get("href") and not self.hidden():
            self.links.append({"href": a["href"], "rel": a.get("rel", "").lower().split(), "at": self.size})

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break
        self.put("\n")

    def handle_data(self, data):
        # Слово «Реклама» внутри ссылки бывает пунктом меню, пометкой его не считаем
        if self.hidden():
            return
        in_link = any(t == "a" for t, _ in self.stack)
        self.put(re.sub(r"реклама", "·······", data, flags=re.I) if in_link else data)


def same_site(host, domain):
    host, domain = (host or "").lower(), domain.lower()
    return host == domain or host.endswith("." + domain)


def check_page(html, domain):
    page = Page()
    page.feed(html)
    page.close()
    text = "".join(page.parts)
    ads = [x for x in page.links if same_site(urlsplit(x["href"]).hostname, domain)]
    result = []
    for x in ads:
        around = text[max(0, x["at"] - NEAR):x["at"] + NEAR]
        problems = []

        def add(level, code, message):
            problems.append({"level": level, "code": code, "message": message})

        if not LABEL.search(around):
            add("error", "label", "Рядом со ссылкой нет видимой пометки «Реклама»")
        if not COMPANY.search(around) and not INN.search(around):
            add("error", "advertiser", "Рядом не найден рекламодатель, проверьте вручную")
        in_link = parse_qs(urlsplit(x["href"]).query).get("erid", [])
        in_text = [t.rstrip(".") for t in ERID.findall(around) if t]
        tokens = in_link + in_text
        if not tokens:
            add("error", "erid", "Нет erid ни в ссылке, ни рядом")
        elif any(not TOKEN.match(t) or PLACEHOLDER.match(t) for t in tokens):
            add("error", "erid", "Вместо erid заглушка или неверная запись")
        elif in_link and in_text and in_link[0] not in in_text:
            add("warning", "erid", "Erid в ссылке и в тексте рядом разные")
        if "sponsored" not in x["rel"]:
            level = "warning" if "nofollow" in x["rel"] else "error"
            add(level, "rel", 'Для оплаченной ссылки нужен rel="sponsored"')
        result.append({"href": x["href"], "findings": problems})
    return result


def main(argv=None):
    p = argparse.ArgumentParser(description="Проверка рекламных ссылок на странице")
    p.add_argument("file", help="сохраненная страница HTML или - для чтения со входа")
    p.add_argument("--advertiser", required=True, help="домен рекламодателя, например example.com")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    raw = a.advertiser if "//" in a.advertiser else "//" + a.advertiser
    domain = (urlsplit(raw).hostname or "").lower()
    domain = domain[4:] if domain.startswith("www.") else domain
    try:
        if not domain:
            raise ValueError("не указан домен рекламодателя")
        if a.file == "-":
            html = sys.stdin.read()
        else:
            with open(a.file, encoding="utf-8-sig") as f:
                html = f.read()
        result = check_page(html, domain)
    except (OSError, ValueError) as e:
        print(f"Не удалось проверить страницу: {e}", file=sys.stderr)
        return 2
    if not result:
        print(f"Ссылок на {domain} нет. Если ссылка идет через перенаправление, укажите его домен.", file=sys.stderr)
        return 2
    errors = sum(f["level"] == "error" for x in result for f in x["findings"])
    if a.json:
        print(json.dumps({"ok": not errors, "links": result}, ensure_ascii=False, indent=2))
    else:
        for x in result:
            print(x["href"])
            for f in x["findings"]:
                print(f"  {'Ошибка' if f['level'] == 'error' else 'Внимание'}: {f['message']}")
            if not x["findings"]:
                print("  Замечаний по форме нет")
        print("Внешние стили не учтены, посмотрите страницу на компьютере и телефоне.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())

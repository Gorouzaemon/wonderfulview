#!/usr/bin/env python3
"""
各スキー場の公式サイトの「お知らせ」を読んで、トップページのニュース欄のデータ data/news.js を作り直すプログラム。

・AI は使っていない。お知らせの一覧（日付・見出し・リンク）を読んで、tools/news_rules.py のルールで選ぶだけ。
  載せるもの・順番・出しておく日数を変えたいときは、このファイルではなく tools/news_rules.py を直す。
・GitHub Actions が1日に何回か自動で動かす（いつ動くかは .github/workflows/update-news.yml に書いてある）。
・Python の標準機能だけで動くので、何もインストールしなくてよい。

手元で試すとき（サイトのフォルダで実行）:
    python tools/update_news.py          data/news.js を作り直す
    python tools/update_news.py --show   何も書きかえずに、どのお知らせがどう分けられたかを見る

大事な決まり:
・見出しは公式サイトに書いてあるとおりに載せて、公式サイトのお知らせへリンクする。本文や写真は写さない。
・読めなかったスキー場は、前回読めた分を出しておく。1日くらい続けて読めないときだけ、最後に失敗として終わる
  （GitHub がメールで知らせてくれる）。
・ニュースには1つずつ「いつまで出すか」（until）が付いている。このプログラムが止まっても、古いニュースはページから自動で消える。
"""
import argparse
import concurrent.futures
import datetime as dt
import difflib
import email.utils
import html
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import news_rules as rules                      # noqa: E402  載せるもののルール
from update_snow import JST, PARALLEL, fetch    # noqa: E402  ページの読み方は営業情報のプログラムと同じ

ROOT = os.path.dirname(HERE)
OUTPUT = os.path.join(ROOT, "data", "news.js")

# ---------------------------------------------------------
# 設定
# ---------------------------------------------------------
RETRY_WAITS = [10, 30]      # 取得に失敗したとき、次に試すまで待つ秒数（＝あと2回試す）
LOOK_BACK_DAYS = 200        # 何日前のお知らせまで読むか（シーズン前に出た「1月8日はリフト無料」のような予告も拾うため）
NOTIFY_AFTER_FAILURES = 6   # 同じスキー場が何回続けて読めなかったら失敗として知らせるか（1日に6回動くので、約1日）
TITLE_LENGTH = 120          # 見出しがこれより長いときは「…」で切る


class Source:
    """お知らせを読みに行くところ1つ"""

    def __init__(self, key, name, name_en, url, home, default=None, pages=1):
        self.key, self.name, self.name_en = key, name, name_en
        self.url, self.home, self.default = url, home, default
        self.pages = pages                          # 一覧の何ページ目まで読むか


# 読みに行くお知らせの一覧。多くのスキー場のサイトは WordPress という道具で作られていて、
# お知らせの一覧をプログラムで読むための入口（/wp-json/wp/v2/…）が公開されている。
# 八方・五竜・奥伊吹は、その入口が海外からは使えない（サーバーの会社の初めからの設定。GitHub のコンピューターは海外にある）。
# だから、だれでも見られるふつうの一覧のページか、お知らせの配信（RSS）を読む。
# 日本のパソコンからは入口も読めてしまうので、手元で動いたからといって入口に戻さないこと。
# 白馬コルチナは、公式サイトがメンテナンス中でお知らせの一覧がない（2026/12/29 時点）。戻ったらここに足す
SOURCES = [
    Source("zao", "蔵王温泉", "Zao Onsen",
           "https://zaomountainresort.com/wp-json/wp/v2/posts", "https://zaomountainresort.com/"),
    Source("madarao", "斑尾高原", "Madarao Kogen",
           "https://www.madarao.jp/wp-json/wp/v2/posts", "https://www.madarao.jp/"),
    Source("shiga", "志賀高原", "Shiga Kogen",            # 入口が空なので、お知らせのページを読む
           "https://www.shigakogen.gr.jp/news", "https://www.shigakogen.gr.jp/"),
    Source("tsugaike", "栂池高原", "Tsugaike Kogen",      # 入口が閉じられているので、お知らせの配信（RSS）を読む
           "https://www.tsugaike.gr.jp/feed/", "https://www.tsugaike.gr.jp/"),
    Source("iwatake", "白馬岩岳", "Hakuba Iwatake",
           "https://iwatake-mountain-resort.com/wp-json/wp/v2/posts", "https://iwatake-mountain-resort.com/"),
    Source("happo", "白馬八方尾根", "Hakuba Happo-One",   # 一覧のページ（1ページに15件）
           "https://www.happo-one.jp/news/", "https://www.happo-one.jp/", pages=2),
    Source("goryu", "白馬五竜", "Hakuba Goryu",           # 配信（1ページに10件）
           "https://www.hakubagoryu.jp/feed/?post_type=news", "https://www.hakubagoryu.jp/", pages=2),
    Source("goryu_event", "白馬五竜", "Hakuba Goryu",     # イベントだけの配信（終わったイベントは出てこない）
           "https://www.hakubagoryu.jp/feed/?post_type=event", "https://www.hakubagoryu.jp/", default="event"),
    Source("hakuba47", "Hakuba47", "Hakuba47",
           "https://hakuba47.co.jp/ja/wp-json/wp/v2/news", "https://hakuba47.co.jp/"),
    Source("hakuba47_event", "Hakuba47", "Hakuba47",      # イベントだけの一覧
           "https://hakuba47.co.jp/ja/wp-json/wp/v2/event", "https://hakuba47.co.jp/", default="event"),
    Source("okuibuki", "奥伊吹", "Okuibuki",              # お得な日とイベントの一覧（1ページに12件。出た日は書いていない）
           "https://www.okuibuki.co.jp/news/category/event/", "https://www.okuibuki.co.jp/", pages=4),
    Source("biwako", "琵琶湖バレイ", "Biwako Valley",
           "https://www.biwako-valley.com/wp-json/wp/v2/n_topics", "https://www.biwako-valley.com/"),
]


# ---------------------------------------------------------
# お知らせの一覧を読む（どれも [(出た日, 見出し, リンク), …] を返す）
# ---------------------------------------------------------
def plain(text):
    """HTML の印を外して、空白を1つにまとめる"""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", text))).strip()


def read_wordpress(text):
    return [(dt.datetime.fromisoformat(row["date"]).replace(tzinfo=JST), plain(row["title"]["rendered"]), row["link"])
            for row in json.loads(text)]


def read_rss(text):
    notices = []
    for item in re.findall(r"<item>(.*?)</item>", text, re.S):
        def part(tag):
            found = re.search(rf"<{tag}>(.*?)</{tag}>", item, re.S).group(1)
            return html.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", found)).strip()
        notices.append((email.utils.parsedate_to_datetime(part("pubDate")).astimezone(JST), plain(part("title")), part("link")))
    return notices


def read_shiga(text):
    cards = re.findall(r'<a href="([^"]+)"[^>]*c-card-media__wrapper.*?c-card-media__date">\s*([\d.]+)\s*<.*?'
                       r'c-card-media__headline">(.*?)</h3>', text, re.S)
    return [(dt.datetime.strptime(date, "%Y.%m.%d").replace(tzinfo=JST), plain(title), html.unescape(link))
            for link, date, title in cards]


def read_happo(text):
    rows = re.findall(r'<a href="([^"]+)">\s*<span class="entry-date">\s*([\d.]+)\s*</span>\s*'
                      r'<span class="entry-title">(.*?)</span>', text, re.S)
    return [(dt.datetime.strptime(date, "%Y.%m.%d").replace(tzinfo=JST), plain(title), html.unescape(link))
            for link, date, title in rows]


def read_okuibuki(text):
    rows = re.findall(r'<a href="([^"]+)" class="cms-item01">.*?cms-item01__txt">(.*?)</p>', text, re.S)
    return [(None, plain(title), html.unescape(link)) for link, title in rows]    # 出た日は書いていない


READERS = {"shiga": read_shiga, "tsugaike": read_rss, "goryu": read_rss, "goryu_event": read_rss,
           "happo": read_happo, "okuibuki": read_okuibuki}  # ここに無いものは read_wordpress で読む


def read_pages(source, url):
    """一覧を1ページ目から順に読んで、つなげる。2ページ目より先は、なければそこで終わり"""
    notices = []
    for page in range(1, source.pages + 1):
        more = "" if page == 1 else f"&paged={page}" if "?" in url else f"page/{page}/"
        try:
            notices += READERS.get(source.key, read_wordpress)(fetch(url + more))
        except urllib.error.HTTPError as error:
            if page == 1 or error.code != 404:
                raise
            break
    return notices


def guess_date(source, notice, today):
    """出た日が書いていないお知らせ（奥伊吹）に、仮の日付を付ける。

    見出しに日にちが書いてあるお得とイベントだけを、その日のずっと前に出た予告として扱う（その日が近づいたら出る）。
    曜日が合わないものは、前の年の古いお知らせなので使わない。
    """
    published, title, link = notice
    if published:
        return notice
    start = dates_in(title, None, today)[0]
    if not start or rules.judge(title, source.default)[0] not in rules.SOON_KINDS:
        return None
    weekday = re.search(rf"(?<!\d){start.month}[月/]{start.day}日?\s*\(([月火水木金土日])", unicodedata.normalize("NFKC", title))
    if weekday and "月火水木金土日".index(weekday.group(1)) != start.weekday():
        return None
    return dt.datetime.combine(start - dt.timedelta(days=rules.FAR_DAYS + 1), dt.time(), JST), title, link


def download(source, now):
    """1つの一覧を読む。失敗したら少し待ってやり直す。読めなければ None"""
    url = source.url
    if "/wp-json/" in url:
        since = (now - dt.timedelta(days=LOOK_BACK_DAYS)).strftime("%Y-%m-%dT00:00:00")
        url += f"?per_page=100&after={since}&_fields=date,title,link"
    for wait in RETRY_WAITS + [None]:
        try:
            notices = read_pages(source, url)
            if not notices and "/wp-json/" not in url:
                raise ValueError("お知らせが1つも見つからない（ページの作りが変わったかもしれない）")
            print(f"取得OK {source.name} {len(notices)}件 {source.url}")
            return [notice for notice in (guess_date(source, notice, now.date()) for notice in notices) if notice]
        except Exception as error:
            print(f"取得失敗 {source.name} {url} : {error}")
            if wait is None:
                return None
            time.sleep(wait)


# ---------------------------------------------------------
# 見出しに書いてある日付を読む
# ---------------------------------------------------------
DAY = r"(?:(20\d\d)[年/.])?(?<![\d:])(\d{1,2})[月/](\d{1,2})(?:日|(?![\d/:]))"
WEEKDAY = r"(?:\s*\([^()]{1,6}\))?"      # (土) や (月・祝)
TIME = r"(?:\s*\d{1,2}[:時]\d{0,2}分?)?"
RANGE = re.compile(DAY + WEEKDAY + r"[」』]?\s*[~〜\-–―]+\s*[「『]?(?:(20\d\d)[年/.])?(?:(\d{1,2})[月/])?(\d{1,2})日?(?![\d/:月])")
UNTIL = re.compile(DAY + WEEKDAY + TIME + r"[」』]?\s*(?:まで|(?:にて|で|をもって).{0,8}(?:終了|締切|締め切))")
FROM = re.compile(DAY + WEEKDAY + TIME + r"[」』】]?\s*(?:[~〜]|から|より|以降|スタート|(?:.{0,4}(?:開始|再開|発売)))")
MONTH_DAYS = re.compile(r"【(\d{1,2})月】\s*(\d{1,2}日(?:\s*[,、]\s*\d{1,2}日)*)")   # 【1月】5日,13日,22日
SINGLE = re.compile(DAY + r"((?:\s*[,、]\s*\d{1,2}日)*)")                               # 3月3日,4日,5日


def near(year, month, day, published):
    """月日 → 日付。年が書いていなければ、お知らせが出た日に合う年にする（12月に出た「1/8」は来年）"""
    for candidate in ([int(year)] if year else [published.year - 1, published.year, published.year + 1]):
        try:
            date = dt.date(candidate, int(month), int(day))
        except ValueError:
            return None
        if year or date >= published - dt.timedelta(days=60):
            return date
    return None


def dates_in(title, kind, published):
    """見出しに書いてある (始まる日, 終わる日)。書いていないほうは None"""
    text = unicodedata.normalize("NFKC", title)
    found = MONTH_DAYS.search(text)
    if found:
        days = [int(day) for day in re.findall(r"\d+", found.group(2))]
        return near(None, found.group(1), days[0], published), near(None, found.group(1), days[-1], published)
    found = RANGE.search(text)
    if found:
        year, month, day, year2, month2, day2 = found.groups()
        start = near(year, month, day, published)
        end = near(year2, month2 or month, day2, start or published)
        if start and end and end >= start:
            return start, end
    found = UNTIL.search(text)
    if found:
        return None, near(*found.groups(), published)
    found = FROM.search(text)
    if found:
        return near(*found.groups(), published), None
    found = SINGLE.search(text)
    if found:
        start = near(*found.groups()[:3], published)
        if kind == "open" or not start:        # 「11月22日 グランドオープン」は、その日から始まる
            return start, None
        last = re.findall(r"\d+", found.group(4))
        return start, near(start.year, start.month, last[-1], published) if last else start
    return None, None


# ---------------------------------------------------------
# ルールに当てはめて、出すものを選ぶ
# ---------------------------------------------------------
DAYS = {key: days for key, _, _, days in rules.KINDS}
REOPEN = re.compile("再開|再オープン|復旧|運行開始|営業開始|オープン|OPEN")
FACILITY = re.compile(r"[^\s「」『』【】()・,、。!！~〜:：/／]{2,}?(?:リフト|ゴンドラ|クワッド|トリプル|ロープウェイ|ロープウエイ|ゲレンデ|コース)+")


def core(title):
    """見出しから、日付や決まり文句を取った中身（同じ話の続きかどうかをくらべるため）"""
    text = unicodedata.normalize("NFKC", title)
    text = re.sub(r"【[^】]{0,6}】|\([^)]{0,3}\)|お知らせ|ご?案内|について|に関する|情報", "", text)
    return re.sub(r"[\W\d_]|[月日年]", "", text)


def same_story(a, b):
    return difflib.SequenceMatcher(None, core(a), core(b)).ratio() >= 0.6


def is_over(old, new):
    """古い「運休」のあとに、同じリフト（またはスキー場全体）の「再開」が出たか"""
    if old["kind"] != "stop" or new["kind"] == "stop" or not REOPEN.search(new["title"]):
        return False
    before, after = FACILITY.findall(old["title"]), FACILITY.findall(new["title"])
    if not before or not after:
        return not before and not after
    return any(a in b or b in a for a in before for b in after)


def to_item(source, notice, today):
    """お知らせ1つ → ニュース1つ。載せないもの・出す期間でないものは None"""
    published, title, link = notice
    kind, _, main = rules.judge(title, source.default)
    if not kind:
        return None
    days = rules.SHORT_DAYS if kind == "stop" and not main else DAYS[kind]
    first = published.date()                       # この日から出す
    start, end = dates_in(title, kind, first)
    base = max(first, start or first)              # この日から数えて、決まった日数だけ出す
    soon = kind in rules.SOON_KINDS and (base - first).days > rules.FAR_DAYS
    if soon:
        first = base - dt.timedelta(days=rules.SOON_DAYS)
    last = base + dt.timedelta(days=days)
    if end:                                        # 終わる日が書いてあれば、その日まで（長くても30日）
        last = min(end, base + dt.timedelta(days=30 if kind in rules.SOON_KINDS else days))
    if not first <= today <= last:
        return None
    if not link.startswith(source.home):           # よそのサイトへのリンクは使わない
        link = source.home
    return {
        "id": source.key, "name": source.name, "nameEn": source.name_en, "kind": kind,
        "title": title if len(title) <= TITLE_LENGTH else title[:TITLE_LENGTH - 1] + "…",
        "url": link,
        "date": published.date().isoformat(),      # お知らせが出た日
        "start": base.isoformat() if soon else None,  # 前に出た予告のときだけ、その当日の日付
        "until": last.isoformat(),                 # この日が過ぎたら、ページが自動で隠す
        # ならべる順：先に出すもの → 運休なら、いつまでか決まっていないもの → 新しいもの
        "order": [0 if main else 1, 1 if kind == "stop" and end else 0, first.isoformat() if soon else published.isoformat()],
    }


def choose(items):
    """同じ話は新しいほうだけにして、種類ごとに1つずつ順番に取り出してならべる"""
    kept = []
    for item in sorted(items, key=lambda item: item["order"][2], reverse=True):
        newer = [other for other in kept if other["name"] == item["name"]]
        if any((other["kind"] == item["kind"] and same_story(other["title"], item["title"])) or is_over(item, other)
               for other in newer):
            continue
        kept.append(item)

    groups = [[item for item in kept if item["kind"] == kind] for kind in DAYS]
    for group in groups:
        group.sort(key=lambda item: item["order"][:2])   # 残りの順番は、上でそろえた新しい順のまま
    chosen, count = [], {}
    while any(groups) and len(chosen) < rules.MAX_ITEMS:
        for group in groups:
            while group:                                # この種類から1つ取り出す（多すぎるスキー場は飛ばす）
                item = group.pop(0)
                if count.get(item["name"], 0) < rules.MAX_PER_RESORT:
                    count[item["name"]] = count.get(item["name"], 0) + 1
                    chosen.append(item)
                    break
    return chosen[:rules.MAX_ITEMS]


# ---------------------------------------------------------
# 書き出す
# ---------------------------------------------------------
def load_previous(path):
    try:
        with open(path, encoding="utf-8") as file:
            return json.loads(file.read().split("window.SKI_NEWS = ", 1)[1].rstrip().rstrip(";"))
    except (OSError, IndexError, ValueError):
        return {}


def write_data(data, path):
    with open(path, "w", encoding="utf-8", newline="\n") as file:
        file.write("// このファイルは tools/update_news.py が毎日自動で書き換えます（手で直さなくてOK）\n"
                   "window.SKI_NEWS = " + json.dumps(data, ensure_ascii=False, indent=2) + ";\n")


def table(notices, chosen):
    """どのお知らせがどう分けられたかの一覧（--show と、GitHub の実行結果のページに出す）"""
    names = {key: name for key, name, *_ in rules.KINDS}
    shown = {(item["name"], item["url"], item["title"][:40]) for item in chosen}
    lines = ["| 出た日 | スキー場 | 種類 | 決め手 | ニュース欄 | 見出し |", "|---|---|---|---|---|---|"]
    for source, (published, title, link) in notices:
        kind, word, _ = rules.judge(title, source.default)
        mark = "出す" if (source.name, link, title[:40]) in shown else ""
        cells = [f"{published:%m/%d}", source.name, names.get(kind, "載せない"), word, mark, title]
        lines.append("| " + " | ".join(cell.replace("|", "｜") for cell in cells) + " |")
    return "\n".join(lines)


def main():
    sys.stdout.reconfigure(errors="replace")   # 表示できない文字があっても止まらないように
    parser = argparse.ArgumentParser(description="スキー場のお知らせを読み取って data/news.js を作る")
    parser.add_argument("--output", default=OUTPUT, help="書き出すファイル")
    parser.add_argument("--show", action="store_true", help="書き出さずに、最近のお知らせの分け方だけを見る")
    args = parser.parse_args()

    now = dt.datetime.now(JST)
    today = now.date()
    previous = load_previous(args.output)
    with concurrent.futures.ThreadPoolExecutor(max_workers=PARALLEL) as pool:
        results = list(zip(SOURCES, pool.map(lambda source: download(source, now), SOURCES)))

    items, notices, failures = [], [], {}
    for source, found in results:
        if found is None:                      # 読めなかったら、前回の分をそのまま出しておく
            failures[source.key] = previous.get("failures", {}).get(source.key, 0) + 1
            items += [item for item in previous.get("items", [])
                      if item["id"] == source.key and item["until"] >= today.isoformat() and item["kind"] in DAYS]
            continue
        found = [notice for notice in found if "/en/" not in notice[2]]    # 五竜は、同じお知らせの英語版が並んでいる
        notices += [(source, notice) for notice in found]
        items += [item for item in (to_item(source, notice, today) for notice in found) if item]
    chosen = choose(items)

    recent = [row for row in notices if (today - row[1][0].date()).days <= 14]
    recent.sort(key=lambda row: row[1][0], reverse=True)
    summary = table(recent, chosen)
    if args.show:
        print(summary)
        return 0
    write_data({
        "updatedAt": now.isoformat(timespec="seconds"),
        "kinds": {key: {"ja": name, "en": name_en} for key, name, name_en, _ in rules.KINDS},
        "items": chosen,
        "failures": failures,
    }, args.output)
    print(f"--- {now:%m/%d %H:%M} ニュース {len(chosen)}件 ---")
    for item in chosen:
        print(f"{item['kind']:6} {item['name']} {item['date']} 〜{item['until']} {item['title'][:60]}")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as file:
            file.write(f"## 最近14日のお知らせの分け方（{now:%m/%d %H:%M}）\n\n{summary}\n")

    repeated = [source.name for source in SOURCES if failures.get(source.key, 0) >= NOTIFY_AFTER_FAILURES]
    if repeated:
        print(f"{NOTIFY_AFTER_FAILURES}回続けて読めなかったスキー場: " + "、".join(repeated))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

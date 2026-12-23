"""
例年の積雪（data/snow-normal.js）を作るプログラム。

トップページの「例年 90cm」「かなり少ない」と、積雪グラフの灰色の点線に使う数字を作る。
毎日動かすものではない。冬が1つ終わったら（5月より後に）、パソコンで1回動かせばよい（AI は使っていない）。

    python -I tools/build_normal.py

【もとの数字】
・data/snow-past.csv … 過去の冬に、各スキー場の公式サイトに出ていた積雪。
    Web Archive（https://web.archive.org/）に保存されている公式サイトのページから読んだもの。
    1行 ＝ スキー場の id, 日付, いちばん多い地点の積雪 cm, 読んだページ
・data/snow-history.js … このサイトが毎日書きためている積雪。
    終わった冬の分だけを使う（今シーズンは「いま」なので、例年には入れない。5月になったら終わったとみなす）

【計算のしかた】
1. 冬ごとに、記録のある日を直線でつなぐ（記録の間が MAX_GAP_DAYS 日より空いている所はつながない）
2. 10日ごとの日付で、それぞれの冬の積雪を読む（つながらない日は、NEAR_DAYS 日以内の記録があればその数字を使う）
3. その真ん中の値（中央値）を例年とする。大雪の冬や雪の少ない冬が1つあっても、引っぱられにくい
4. MIN_WINTERS 回分の冬がそろわない日は、「分からない」（null）にする
"""

import csv
import datetime as dt
import json
import os
import re
import statistics
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAST = os.path.join(ROOT, "data", "snow-past.csv")
HISTORY = os.path.join(ROOT, "data", "snow-history.js")
OUTPUT = os.path.join(ROOT, "data", "snow-normal.js")

MAX_GAP_DAYS = 60   # 記録と記録の間がこれより空いていたら、その間は「分からない」とみなす
NEAR_DAYS = 7       # 前か後ろにしか記録がない日は、この日数以内の記録をそのまま使う（12月は雪がすぐ増えるので、長くしすぎない）
MIN_WINTERS = 4     # 例年と呼ぶのに必要な冬の数
WINTERS = 8         # 新しいほうから何回分の冬を使うか（古い冬は、測る場所や気候が今とちがうので使わない）
DAYS = ["11-21", "12-01", "12-11", "12-21", "01-01", "01-11", "01-21", "02-01", "02-11", "02-21",
        "03-01", "03-11", "03-21", "04-01", "04-11"]


def winter_of(date):
    """その日が、何年に始まった冬か（2027-01-15 → 2026）"""
    return date.year if date.month >= 8 else date.year - 1


def day_in_winter(winter, month_day):
    """「01-11」を、その冬の日付にする"""
    month, day = map(int, month_day.split("-"))
    return dt.date(winter if month >= 8 else winter + 1, month, day)


def is_over(winter, today):
    """その冬が終わったか（5月になったら終わったとみなす）"""
    return today >= dt.date(winter + 1, 5, 1)


def load_past(today):
    """{スキー場の id: {冬: {日付: cm}}}"""
    data = {}

    def add(resort, date, cm):
        data.setdefault(resort, {}).setdefault(winter_of(date), {})[date] = cm

    with open(PAST, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            add(row["id"], dt.date.fromisoformat(row["date"]), int(row["cm"]))

    with open(HISTORY, encoding="utf-8") as f:
        text = f.read()
    days = json.loads(text[text.index("{"):text.rindex("}") + 1])["days"]
    for day in days:
        date = dt.date.fromisoformat(day["date"])
        if is_over(winter_of(date), today):
            for resort, (_, high) in day["snow"].items():
                add(resort, date, high)
    return data


def value_on(records, date):
    """1つの冬の記録 {日付: cm} から、その日の積雪を読む。前後の記録を直線でつなぐ。分からなければ None"""
    if date in records:
        return records[date]
    before = [d for d in records if d < date]
    after = [d for d in records if d > date]
    if before and after:
        a, b = max(before), min(after)
        if (b - a).days <= MAX_GAP_DAYS:
            return records[a] + (records[b] - records[a]) * (date - a).days / (b - a).days
    near = min(records, key=lambda d: abs((d - date).days))
    return records[near] if abs((near - date).days) <= NEAR_DAYS else None


def main():
    data = load_past(dt.date.today())
    with open(HISTORY, encoding="utf-8") as f:
        order = re.findall(r'"([a-z]+)": \[', f.read())
    resorts, counts = {}, {}
    used = set()
    for resort in sorted(data, key=lambda r: order.index(r) if r in order else 99):
        winters = sorted(data[resort])[-WINTERS:]
        line, count = [], []
        for month_day in DAYS:
            values = {}
            for winter in winters:
                value = value_on(data[resort][winter], day_in_winter(winter, month_day))
                if value is not None:
                    values[winter] = value
            count.append(len(values))
            if len(values) >= MIN_WINTERS:
                line.append(round(statistics.median(values.values())))
                used.update(values)
            else:
                line.append(None)
        resorts[resort], counts[resort] = line, count
        print(f"{resort:9}", " ".join("   -" if v is None else f"{v:4}" for v in line))
        print(" " * 9, " ".join(f" ({n})" for n in count))

    first, last = min(used), max(used) + 1  # 冬の始まりの年〜終わりの年
    lines = [
        "// 例年の積雪（いちばん多い地点の cm）。過去の冬に各スキー場の公式サイトが発表した積雪の、同じ時期の真ん中の値。",
        "// tools/build_normal.py が data/snow-past.csv から作る（手で直さない）。null ＝ 記録が足りなくて分からない日",
        "window.SNOW_NORMAL = {",
        f'"seasons": [{first}, {last}],',
        f'"days": {json.dumps(DAYS)},',
        '"resorts": {',
        ",\n".join(f'"{resort}": {json.dumps(line)}' for resort, line in resorts.items()),
        "}};",
    ]
    with open(OUTPUT, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print(f"{first}〜{last} の冬の記録から、{len(resorts)} か所の例年を書き出しました")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

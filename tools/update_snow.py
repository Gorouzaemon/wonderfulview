#!/usr/bin/env python3
"""
スキー場の「積雪」「滑走可否」「滑走できるコース数」を公式サイトから読み取り、
「今日の天気と最高・最低気温」を天気予報サービス（Open-Meteo）から読み取って、
data/snow.js を作り直すプログラム。

・積雪は、公式ページに載っている地点（ふもと〜山頂）の「少ない〜多い」で出す（例：0〜100cm）。
  1か所しか載っていないスキー場は、その1か所の数字。
・天気は今日から3日分の予報を保存し、ページは「今日」の分を出す。
  GitHub の実行が遅れて日付が変わっても、前の日に保存した今日の予報が出る。

・AI は使っていない。決まったページを1回ずつ読んで、決まった場所の文字を拾うだけ。
・GitHub Actions が毎朝自動で動かす（いつ・どうやって動くかは .github/workflows/update-snow.yml に書いてある）。
・Python の標準機能だけで動くので、何もインストールしなくてよい。

手元で試すとき（サイトのフォルダで実行）:
    python tools/update_snow.py

大事な決まり:
・知らない言葉が出てきたら、勝手に推測せず「読めなかった」にする。
  ただし、どのスキー場でも意味がはっきりしている言葉（「運休」「クローズ」「滑走可」「一部滑走可」など）と、
  何も書かれていない欄（＝まだ営業していない）は読む（OPEN_WORDS・PARTIAL_WORDS・CLOSED_WORDS）。
・更新が止まっている古い情報は使わない（オフシーズンのページには春の積雪が残っているため）。
・読めなかったスキー場は、24時間以内に読めた前回の情報があればそれを出す
  （ページには「◯月◯日◯時◯分の情報」と小さく出る）。それも無ければ「unknown」（「公式サイトを確認」と出る）。
・同じスキー場が2回続けて読めなかったら、最後に失敗として終わる（GitHub がメールで知らせてくれる）。
  1回だけの失敗（サイトの一時的な不調など）では知らせない。
・コース数だけが読めなかったときは「—」にするだけで、失敗にはしない。
・GitHub で動かしたときは、実行結果のページに表と「読めなかった理由」を書き出す。
"""
import argparse
import concurrent.futures
import datetime as dt
import email.utils
import gzip
import html
import json
import os
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request

# ---------------------------------------------------------
# 設定
# ---------------------------------------------------------

# 読みに行くページ（1回の実行で1ページ1回だけ。返事がないときだけ、少し待ってやり直す）
PAGES = {
    "zao": "https://zaomountainresort.com/area-information/",
    "madarao_cond": "https://www.madarao.jp/ski/conditions",  # 斑尾の詳細ページ。ふだんはこちらを読む
    "madarao": "https://www.madarao.jp/ski/",  # 斑尾のトップページ。詳細ページが読めないときの予備
    # 志賀高原のリフト運行状況（https://www.shigakogen.gr.jp/lift_information/）は、2026/12/27 から、
    # ページを開いた後でこのデータを読み込んで表示する作りになった。なのでデータのほうを直接読む
    "shiga": "https://system.shigakogen.gr.jp/api/lift",
    "hakuba": "https://www.hakubavalley.com/weather/",  # 白馬の5行の積雪（と、予備の滑走可否）
    "okuibuki": "https://www.okuibuki.co.jp/gelande/",
    "biwako": "https://www.biwako-valley.com/winter",
    # ここから下は、白馬の各スキー場の公式ページ（コースの一覧。滑走可否とコース数をここから決める）
    # 八方尾根のコース状況のページ（https://www.happo-one.jp/gelande/lift/）は、2026/12/24 から地図の埋め込みになった。
    # なので、その地図（SUPERゲレンデMAP）が読み込んでいるデータのほうを直接読む
    "happo": "https://gelandemap.com/api/public/maps/happo-one/library",
    "iwatake": "https://iwatake-mountain-resort.com/winter/course_lift/",
    "goryu": "https://www.hakubagoryu.jp/ski/gelande/slope-conditions/",  # 五竜と Hakuba47 の両方が載っている
    "cortina": "https://www.hgp.co.jp/cortina/ski/",
    # 栂池のコース状況の地図（my.getslopes.com）は、自動のプログラムのアクセスを断っている（robots.txt）ので読まない。
    # 代わりに、公式サイトのお知らせの配信（RSS）に書かれる「滑走可能コース」の一覧を読む
    "tsugaike_news": "https://www.tsugaike.gr.jp/feed/",
    # ここから下は、白馬の各スキー場の積雪（ふもと〜山頂のいくつかの地点）が載っているページ
    "happo_top": "https://www.happo-one.jp/",               # 黒菱・兎平・ゴンドラ山麓駅
    "goryu_top": "https://www.hakubagoryu.jp/",             # アルプス平・とおみ・いいもり
    "iwatake_top": "https://iwatake-mountain-resort.com/winter/",  # 山頂・山麓
    "tsugaike_top": "https://www.tsugaike.gr.jp/",          # 山頂駅・山麓駅
    # 天気と最高・最低気温（Open-Meteo。10か所まとめて1回で読む）は、下の RESORTS の後で足す
}

USER_AGENT = "Mozilla/5.0 (compatible; SkiZekkeiBot/1.0; +https://cho-zekkei-ski.com/)"
TIMEOUT_SECONDS = 40      # 返事を待つ長さ
RETRY_WAITS = [15, 60]    # 取得に失敗したとき、次に試すまで待つ秒数（＝あと2回試す）
LAST_TRY_WAIT_SECONDS = 120  # それでもだめなページは、全部終わってから2分待って最後にもう1回だけ試す
PARALLEL = 6              # 同時に読みに行くページの数（サイトはばらばらなので、1つのサイトの負荷は増えない）
MAX_AGE_DAYS = 2          # 何日前の情報までを「新しい」とみなすか
MOSTLY_RATIO = 0.7        # 全コースのうちこの割合以上が滑れたら「大部分可」（0.7 ＝ 7割）
MADARAO_TOTAL_COURSES = 32  # 斑尾の全コース数（公式の「25/32コース滑走可能」の分母）
CARRY_OVER_HOURS = 24     # 読めなかったとき、何時間前までに読めた前回の情報なら代わりに出すか
NOTIFY_AFTER_FAILURES = 2  # 同じスキー場が何回続けて読めなかったら失敗として知らせるか

JST = dt.timezone(dt.timedelta(hours=9))

FULL = "full"        # 全面可
MOSTLY = "mostly"    # 大部分可
PARTIAL = "partial"  # 一部可
CLOSED = "closed"    # クローズ
UNKNOWN = "unknown"  # 読めなかった（ページには「公式サイトを確認」と出る）
STATUS_LABELS = {FULL: "全面可", MOSTLY: "大部分可", PARTIAL: "一部可", CLOSED: "クローズ", UNKNOWN: "公式サイトを確認"}

# 公式サイトの言葉 → 状態。ここに無い言葉が出てきたら「読めなかった」扱いになる。
# 新しい言葉が出てきたら、ここに1行足せばよい。

# どのスキー場でも意味がはっきりしている、コース（またはリフト）1本ごとの言葉。
# 下のスキー場ごとの表に無くても、これらは読む。
# クローズの言葉は、後ろに「(強風)」などの理由が付いていてもよい
OPEN_WORDS = {
    "滑走可", "滑走可能", "全面滑走可", "全面滑走可能", "オープン", "OPEN", "営業中", "運行中", "○", "◯",
}
PARTIAL_WORDS = {
    "一部滑走可", "一部滑走可能", "一部滑走不可", "一部オープン", "一部クローズ", "一部閉鎖", "△",
}
CLOSED_WORDS = {
    "クローズ", "CLOSE", "CLOSED", "閉鎖", "閉鎖中", "滑走不可", "滑走禁止",
    "運休", "運休中", "休止", "休止中", "休業", "臨時休業", "営業休止", "営業中止", "営業終了", "営業時間外",
    "準備中", "調整中", "整備中", "点検中", "圧雪中",
    "天候回復待", "天候回復待ち", "天候調査中", "強風運休", "強風のため運休",
    # シーズンが始まる前・終わった後（白馬バレーは「オープン前」に「閉鎖中」と同じ印を付けている）
    "オープン前", "オープン準備中", "営業前", "営業開始前", "シーズン前", "シーズンオフ",
    "今シーズン営業終了", "シーズン営業終了", "営業期間外",
    "×", "X",
}

# スキー場全体の言葉（そのまま4段階になる）
HAKUBA_WORDS = {
    "全面可能": FULL,
    "大部分可能": MOSTLY,
    "一部可能": PARTIAL,
    "滑走不可": CLOSED,
    "閉鎖中": CLOSED,
    "今シーズン営業終了": CLOSED,
}

# コース（またはリフト）1本ごとの言葉（FULL＝滑れる、PARTIAL＝一部だけ滑れる、CLOSED＝滑れない）
ZAO_WORDS = {
    "滑走可": FULL,
    "一部滑走不可": PARTIAL,
    "一部滑走可": PARTIAL,
    "滑走不可": CLOSED,
    "シーズン終了": CLOSED,
}
# 志賀高原のデータでは、コースの状態が番号で書かれている（意味は公式ページのプログラムと同じ）
SHIGA_COURSE_CODES = {
    1: FULL,     # 全面滑走可能
    2: PARTIAL,  # 一部滑走可能
    3: CLOSED,   # 天候回復待
    4: CLOSED,   # 滑走不可
    5: CLOSED,   # 準備中
    6: CLOSED,   # 閉鎖中
}
BIWAKO_WORDS = {
    "オープン予定": FULL,
    "オープン": FULL,
    "○": FULL,
    "一部オープン": PARTIAL,
    "一部オープン予定": PARTIAL,
    "クローズ": CLOSED,
    "クローズ(調整中)": CLOSED,
    "準備中": CLOSED,
    "×": CLOSED,
    "冬季営業終了": CLOSED,
    "営業終了": CLOSED,
}
MADARAO_LIFT_WORDS = {
    "運行": FULL,  # ページには運行時間（8:30〜16:30 など）が書かれている
    "営業終了": CLOSED,
    "運休": CLOSED,
}
# 斑尾の「滑走可能コース」の一覧に並ぶけれど、公式のコース数には入っていないもの（スノーパーク）
MADARAO_NOT_COURSES = re.compile(r"SNOW ?BASE|パーク|PARK", re.IGNORECASE)
OKUIBUKI_COURSE_WORDS = {
    "OPEN": FULL,
    "CLOSE": CLOSED,
    "CLOSED": CLOSED,
    "○": FULL,       # ページでは赤い丸の印（lcl-course__mark）
    "◯": FULL,
    "×": CLOSED,
    "準備中": CLOSED,  # まだ滑れない
}
# 奥伊吹の「オープンコース予定」で数えないグループ（キッズパークなど、ゲレンデのコースではないもの）
OKUIBUKI_SKIP_GROUPS = re.compile(r"雪遊び|レジャー")
# 八方尾根の地図のデータで、コースの状態を表す言葉（意味は地図のプログラムと同じ）
HAPPO_COURSE_WORDS = {
    "open": FULL,         # オープン
    "partial": PARTIAL,   # 一部滑走
    "groomed": FULL,      # 圧雪
    "ungroomed": FULL,    # 非圧雪
    "preparing": CLOSED,  # 準備中
    "preopen": CLOSED,    # オープン前
    "closed": CLOSED,     # クローズ
    "ended": CLOSED,      # 営業終了
}
# 栂池高原の公式サイト（ゲレンデ情報のページ）に載っている10コース
TSUGAIKE_COURSES = ["鐘の鳴る丘", "からまつ", "親の原", "御殿場", "栂の森", "白樺", "丸山", "ハンの木", "チャンピオン", "馬の背"]
# 「ハンの木高速ペアリフト」「白樺駅」のような、リフトや駅の名前はコースとして数えない
TSUGAIKE_COURSE = re.compile(
    f"({'|'.join(TSUGAIKE_COURSES)})" + r"(?!第\d|高速|クワッド|ペア|トリプル|スカイライナー|ロマンス|駅)")
# お知らせの「滑走可能コース」の一覧に並ぶけれど、その10コースには入らないもの
# （連絡路の林道、「◯◯リフト乗り場から◯◯駅まで」のような区間、スノーパークなど）
TSUGAIKE_NOT_COURSES = re.compile(r"林道|リフト|パーク|PARK|スノーランド", re.IGNORECASE)
TSUGAIKE_NOTICE_DAYS = 14  # 栂池のお知らせは何日前のものまで使うか（状況が変わらない間は、新しいお知らせが出ないため）
IWATAKE_COURSE_CLASSES = {
    "ok": FULL,
    "mid": PARTIAL,
    "ng": CLOSED,
}
# 五竜と Hakuba47：冬の表記はまだ確認できていない。知らない言葉ならコース数が「—」になるだけ
GORYU_COURSE_WORDS = {
    "滑走可": FULL,
    "滑走可能": FULL,
    "全面滑走可": FULL,
    "全面滑走可能": FULL,
    "オープン": FULL,
    "一部滑走可": PARTIAL,
    "一部滑走可能": PARTIAL,
    "一部滑走不可": PARTIAL,
    "滑走不可": CLOSED,
    "クローズ": CLOSED,
    "閉鎖": CLOSED,
    "閉鎖中": CLOSED,
    "営業終了": CLOSED,
}
# 五竜と Hakuba47 の表で数えない行（早朝・ナイターの時間帯の行と、「*」で始まるコースの細かい区間）
GORYU_SKIP_ROWS = re.compile(r"^\*|早朝営業|ナイター営業")
# 琵琶湖バレイの表で数えない行（ゲレンデのコースではないものと、「12月28日(月)の予定」のような日付の行）
BIWAKO_SKIP_ROWS = re.compile(r"パーク|PARK|モーグル|MOGUL|\d+月\d+日", re.IGNORECASE)


class Unreadable(Exception):
    """ページの形が予想と違って読み取れなかったときのエラー"""


PROBLEMS = []  # 読めなかった理由などのメモ（GitHub の実行結果のページに書き出す）


def note(message):
    """読めなかった理由などを表示して、メモにも残す"""
    print(message)
    PROBLEMS.append(message)


# ---------------------------------------------------------
# 共通の小さな道具
# ---------------------------------------------------------

def squeeze(page):
    """スクリプト・スタイル・コメントを取り除き、改行や連続する空白を1つにまとめる"""
    page = re.sub(r"<script[\s\S]*?</script>", " ", page)
    page = re.sub(r"<style[\s\S]*?</style>", " ", page)
    page = re.sub(r"<!--[\s\S]*?-->", " ", page)
    return re.sub(r"\s+", " ", page)


def plain(fragment):
    """タグを取り除いて文字だけにする（全角の英数字は半角にそろえる）"""
    text = re.sub(r"<[^>]+>", " ", fragment)
    text = unicodedata.normalize("NFKC", html.unescape(text))
    return re.sub(r"\s+", " ", text).strip()


def to_date(text, today=None):
    """「2026/02/15 07:37」「2026.02.01」「2026-03-16 7:33 am」→ 日付（無ければ None）。
    「11/21 9:00観測」のように年が書かれていないときは、today を渡せば今年（年をまたぐときは去年）とみなす"""
    found = re.search(r"(\d{4})[/.\-](\d{1,2})[/.\-](\d{1,2})", text)
    if found:
        return dt.date(int(found.group(1)), int(found.group(2)), int(found.group(3)))
    found = re.search(r"(\d{1,2})\s*[/月]\s*(\d{1,2})", text)
    if today is None or not found:
        return None
    date = dt.date(today.year, int(found.group(1)), int(found.group(2)))
    if date > today + dt.timedelta(days=1):
        date = date.replace(year=today.year - 1)  # 1月に見た「12/31」は去年
    return date


def to_cm(text):
    """「110cm」「300」→ 数字。「- cm」や空欄は None"""
    found = re.search(r"\d+", plain(text))
    return int(found.group()) if found else None


def first(pattern, text, what):
    """text の中から pattern の () の部分を探す。見つからなければ「読めなかった」にする"""
    found = re.search(pattern, text)
    if not found:
        raise Unreadable(f"{what}が見つからない")
    return found.group(1)


def read_json(text):
    """JSON のデータを読む。ページの作りが変わって JSON でなくなったら「読めなかった」にする"""
    try:
        return json.loads(text)
    except ValueError:
        raise Unreadable("データの形が変わった")


def text_lines(fragment):
    """HTML の文章を1行ずつに分けて、文字だけにする（<p>・<br>・<li> などの切れ目で分ける）"""
    lines = re.split(r"<br[^>]*>|</(?:p|div|li|h\d|td)>", re.sub(r"<li[^>]*>", "・", fragment))
    return [line for line in map(plain, lines) if line]


def word_state(word, table, units=True):
    """言葉 → 状態。スキー場ごとの表に無い言葉は、どこでも意味がはっきりしているものだけ読む。
    units=True はコースやリフト1本ごとの言葉（何も書かれていない欄は「まだ営業していない」とみなす）。
    units=False はスキー場全体の言葉（「オープン」だけでは全面かどうか分からないので、クローズの言葉だけ読む）。
    それ以外の知らない言葉は「読めなかった」にする"""
    if word in table:
        return table[word]
    if units:
        if not word:
            return CLOSED  # シーズン前に、状態の欄を空にするスキー場がある
        if word in OPEN_WORDS:
            return FULL
        if word in PARTIAL_WORDS:
            return PARTIAL
    base = re.sub(r"\s*\([^()]*\)$", "", word)  # 「クローズ(強風)」→「クローズ」
    if base in CLOSED_WORDS or table.get(base) == CLOSED:
        return CLOSED
    raise Unreadable(f"知らない言葉「{word}」")


def tally(words, table):
    """コース1本ごとの言葉を数える。戻り値は (滑れる数, 一部だけ滑れる数, 滑れない数)"""
    if not words:
        raise Unreadable("コースの一覧が見つからない")
    counts = {FULL: 0, PARTIAL: 0, CLOSED: 0}
    for word in words:
        counts[word_state(plain(word), table)] += 1
    return counts[FULL], counts[PARTIAL], counts[CLOSED]


def judge(full, partial, closed):
    """コースの数から4段階を決める。全部滑れる＝全面可、7割以上＝大部分可、それ未満＝一部可、0＝クローズ"""
    total = full + partial + closed
    can_ski = full + partial
    if total == 0:
        raise Unreadable("コースの数が0")
    if full == total:
        return FULL
    if can_ski == 0:
        return CLOSED
    return MOSTLY if can_ski / total >= MOSTLY_RATIO else PARTIAL


def course_pair(full, partial, closed):
    """(滑れる数, 一部だけ滑れる数, 滑れない数) → (滑走できるコース数, 全コース数)"""
    return full + partial, full + partial + closed


def report(status, snow, date, courses=None):
    """読み取り結果。snow は [(積雪の数字, その数字の日付), ...]、date はページ全体の更新日、
    courses は (滑走できるコース数, 全コース数)"""
    return {"status": status, "snow": snow, "date": date, "courses": courses}


def is_new(date, today):
    """日付が新しければ True。ページに日付が書かれていない（None）ときも True"""
    return date is None or (today - date).days <= MAX_AGE_DAYS


def apply_age_rule(result, today):
    """古い情報を取り除く。戻り値は (状態, 積雪の数字のリスト)"""
    status = result["status"]
    # 「滑走できる」という情報が古いときは信用しない。
    # 「クローズ」のほうはオフシーズンにページの更新が止まっていても正しいのでそのまま。
    if status in (FULL, MOSTLY, PARTIAL) and not is_new(result["date"], today):
        status = UNKNOWN
    snow = [value for value, date in result["snow"] if value is not None and is_new(date, today)]
    return status, snow


def course_label(pair, date, status, today):
    """(6, 16) → 「6/16」。古い情報や、滑走可否と食い違うときは None（ページには「—」と出る）"""
    if pair is None or status == UNKNOWN:
        return None
    can_ski, total = pair
    if can_ski > 0 and not is_new(date, today):
        return None
    if (status == CLOSED) != (can_ski == 0):
        return None
    return f"{can_ski}/{total}"


def merge_status(statuses):
    """1行に2つのスキー場をまとめるとき（白馬47＆五竜）の状態。低いほうに合わせる"""
    if UNKNOWN in statuses:
        return UNKNOWN
    if len(set(statuses)) == 1:
        return statuses[0]
    # 片方がクローズでも、もう片方が滑れるなら「一部可」
    if CLOSED in statuses:
        return PARTIAL
    return PARTIAL if PARTIAL in statuses else MOSTLY


def snow_label(values):
    """[70, 180] → 「70〜180cm」、[150] → 「150cm」、[] → None"""
    if not values:
        return None
    low, high = min(values), max(values)
    return f"{low}cm" if low == high else f"{low}〜{high}cm"


# ---------------------------------------------------------
# スキー場ごとの読み取り（滑走可否と積雪）
# ---------------------------------------------------------

def read_zao(page):
    """蔵王温泉：コースごとの滑走可否と、エリアごとの積雪・更新日時の表"""
    page = squeeze(page)
    counts = tally(re.findall(r'<td class="kahi"[^>]*>(.*?)</td>', page), ZAO_WORDS)
    areas = re.findall(r'<td class="sekisetsu"[^>]*>(.*?)</td>\s*<td class="date"[^>]*>(.*?)</td>', page)
    snow = [(to_cm(cell), to_date(when)) for cell, when in areas]
    dates = [date for _, date in snow if date]
    if not dates:
        raise Unreadable("更新日時が見つからない")
    return report(judge(*counts), snow, max(dates), course_pair(*counts))


def madarao_course_count(message, cell):
    """斑尾の (滑走できるコース数, 全コース数)。書き方が日によって違うので順番に試す。無ければ None。
    message はお知らせの文章、cell は「滑走可能コース」の欄"""
    found = re.search(r"(\d+)\s*/\s*(\d+)\s*コース\s*滑走可能", plain(message + " " + cell))
    if found:  # 例：25/32コース滑走可能で営業予定です
        return int(found.group(1)), int(found.group(2))

    pattern = r"(\d+)\s*コース\s*滑走可能"
    names = [name for name in re.split(r"[・、,/]", re.sub(r"\([^()]*\)", "", plain(cell))) if name.strip()]
    found = re.search(pattern, plain(cell))
    if found:  # 例：ツリーランコース含む31コース滑走可能
        can_ski = int(found.group(1))
    elif re.search(r"[①-⑳㉑-㉟]", cell):  # 例：①パラダイス ②初心者A ...
        can_ski = len(re.findall(r"[①-⑳㉑-㉟]", cell))
    elif len(names) > 1:  # 例：パラダイス・初心者A・ジャイアント（上部除く）・…・Madarao Snow Base
        can_ski = len([name for name in names if not MADARAO_NOT_COURSES.search(name)])
    else:  # 欄にコースが並んでいないときは、文章から探す。例：16コース滑走可能予定
        found = re.search(pattern, plain(message))
        can_ski = int(found.group(1)) if found else 0
    if not 0 < can_ski <= MADARAO_TOTAL_COURSES:
        return None
    return can_ski, MADARAO_TOTAL_COURSES


def madarao_report(date, snow, lifts, message, cell):
    """斑尾の読み取り結果をまとめる。コース数を優先し、書かれていないときはリフトの運行で判断する"""
    if date is None:
        raise Unreadable("更新日の書き方が分からない")
    snow = [(to_cm(snow), date)]
    words = ["運行" if re.search(r"\d{1,2}:\d{2}", plain(lift)) else lift for lift in lifts]
    lifts = tally(words, MADARAO_LIFT_WORDS)
    if judge(*lifts) == CLOSED:
        # リフトが全部止まっていれば、文章に何と書いてあってもクローズ
        return report(CLOSED, snow, date, (0, MADARAO_TOTAL_COURSES))
    pair = madarao_course_count(message, cell)
    if pair is None:
        note("斑尾のコース数: 書かれていない")
        return report(judge(*lifts), snow, date)
    can_ski, total = pair
    return report(judge(can_ski, 0, total - can_ski), snow, date, pair)


def read_madarao_details(page, today):
    """斑尾高原の詳細ページ（本日のゲレンデコンディション）"""
    page = squeeze(page)
    date = first(r'<p class="is-center t-small">(.*?)</p>', page, "更新日")  # 例：発表 12/27 17:55 / 天候 17:09確認
    message = re.search(r"ゲレンデインフォメーション</h2>.*?<p>(.*?)</p>", page)
    cell = re.search(r'>滑走可能コース</div>\s*<div class="flex-table-cell[^"]*">(.*?)</div>', page)
    table = first(r"リフト運行予定</th>(.*?)(?:table-head|</table>)", page, "リフトの表")
    return madarao_report(
        date=to_date(plain(date), today),
        snow=first(r'>積雪</div>\s*<div class="flex-table-cell[^"]*">(.*?)</div>', page, "積雪"),
        lifts=re.findall(r"<tr>\s*<th[^>]*>.*?</th>\s*<td[^>]*>(.*?)</td>", table),
        message=message.group(1) if message else "",
        cell=cell.group(1) if cell else "",
    )


def read_madarao_top(page, today):
    """斑尾高原のトップページ（2026/12/27 に新しくなった）。コースの一覧は載っていない"""
    page = squeeze(page)
    date = first(r'class="tp-hero-time">\s*<time datetime="([^"]*)"', page, "更新日")
    message = re.search(r'class="tp-mountain-msg">(.*?)</div>', page)
    table = first(r">リフト（\d+本）</h3>\s*<ul[^>]*>(.*?)</ul>", page, "リフトの一覧")
    return madarao_report(
        date=to_date(date, today),
        snow=first(r">積雪</dt>\s*<dd[^>]*>(.*?)</dd>", page, "積雪"),
        lifts=re.findall(r'class="tp-status-state[^"]*">(.*?)</span>\s*</li>', table),
        message=message.group(1) if message else "",
        cell="",
    )


def read_madarao(pages, today):
    """斑尾高原：詳細ページを読む。作りが変わったなどで読めないときは、トップページを読む"""
    try:
        return read_madarao_details(need(pages, "madarao_cond"), today)
    except Unreadable as error:
        note(f"斑尾高原: 詳細ページを読めなかったので、トップページを読む（{error}）")
        return read_madarao_top(need(pages, "madarao"), today)


def read_shiga(text):
    """志賀高原：18のスキー場ごとのコース一覧と積雪。更新日はデータに書かれていない"""
    areas = read_json(text)
    if not isinstance(areas, list) or len(areas) < 10:
        raise Unreadable("スキー場の一覧が見つからない")
    counts = {FULL: 0, PARTIAL: 0, CLOSED: 0}
    snow = []
    for area in areas:
        condition = area["condition"]
        if condition["temperature"] != "":  # 気温が空のスキー場は、公式ページでも積雪が「-」になる
            snow.append((to_cm(str(condition["snow"])), None))
        for course in area["course"]:
            code = int(course["status"])
            if code not in SHIGA_COURSE_CODES:
                raise Unreadable(f"知らない状態の番号「{code}」")
            counts[SHIGA_COURSE_CODES[code]] += 1
    counts = counts[FULL], counts[PARTIAL], counts[CLOSED]
    return report(judge(*counts), snow, None, course_pair(*counts))


def read_hakuba(page, slug):
    """白馬バレーの公式ページ：スキー場ごとの積雪と滑走可否。slug は detail_xxx の xxx。
    滑走可否が読めないときも積雪は使えるように、状態を unknown にして返す
    （白馬の5行の滑走可否は、ふだんは各スキー場の公式ページのほうを使う）"""
    page = squeeze(page)
    for item in page.split('<div class="report-item">')[1:]:
        if re.search(rf'/weather/detail_{slug}/?"', item):
            break
    else:
        raise Unreadable(f"{slug} の欄が見つからない")

    name = first(r'gelande_name">(.*?)</h3>', item, "スキー場名").strip()
    label = plain(first(
        r'slope_status">\s*<span class="status-item">.*?</span>\s*<span class="status-label[^"]*">(.*?)</span>',
        item, "滑走可否"))
    label = label.strip("[] ")
    date = to_date(first(r'class="date">(.*?)</span>', item, "更新日時"))
    snow = [(to_cm(first(r'snow_status">\s*<span class="status-item">(.*?)</span>', item, "積雪")), date)]

    if label:
        try:
            return report(word_state(label, HAKUBA_WORDS, units=False), snow, date)
        except Unreadable as error:
            note(f"白馬バレーの {name}: {error}")
            return report(UNKNOWN, snow, date)

    # シーズン前は滑走可否が空欄になる。リフトが全部止まっていればクローズとみなす
    for lift_item in page.split('<div class="lift-item')[1:]:
        if f"<h3>{name}</h3>" in lift_item:
            lifts = set(re.findall(r'<tr class="status_(\w+)">', lift_item))
            if lifts == {"closed"}:
                return report(CLOSED, snow, date)
            note(f"白馬バレーの {name}: 滑走可否が空欄なのにリフトが動いている")
            return report(UNKNOWN, snow, date)
    raise Unreadable(f"{name} のリフトの表が見つからない")


def okuibuki_course_marks(page):
    """奥伊吹の「オープンコース予定」の欄から、コースごとの印を取り出す。
    同じ形の「リフト運行予定」の欄と、キッズパークなどの雪遊びのグループは数えない"""
    for section in page.split('lcl-course-update">')[1:]:
        if "オープンコース" in section[:100]:
            break
    else:
        raise Unreadable("オープンコースの欄が見つからない")
    section = section.split("lcl-lift")[0]  # ここから下はリフトの欄
    marks = []
    for group in re.split(r'<div class="lcl-course-group">', section)[1:]:
        heading = plain(first(r"<h3[^>]*>(.*?)</h3>", group, "コースのグループ名"))
        if not OKUIBUKI_SKIP_GROUPS.search(heading):
            marks += re.findall(r'<div class="lcl-course__status">(.*?)</div>', group)
    if not marks:
        raise Unreadable("コースの欄が見つからない")
    return marks


def okuibuki_word(mark):
    """コース1本の印 → 言葉"""
    if not mark.strip():
        return "×"  # 何も書かれていないコースはオープンしていない
    if plain(mark):
        return plain(mark)  # 「準備中」など
    if re.search(r"lcl-course__mark|circle|maru|open", mark, re.IGNORECASE):
        return "○"  # 文字のない丸印（ページでは赤い丸）
    raise Unreadable("コースの印の意味が分からない")


def read_okuibuki(page):
    """奥伊吹：「本日の営業」が CLOSE ならクローズ。OPEN ならコースごとの印を数える"""
    page = squeeze(page)
    word = plain(first(r'lcl-open-item__status">(.*?)</em>', page, "本日の営業"))
    date_text = "{}/{}/{}".format(
        first(r'lcl-open-year__num">\s*(\d{4})', page, "年"),
        first(r'lcl-open-date__month">\s*(\d{1,2})', page, "月"),
        first(r'lcl-open-date__day">\s*(\d{1,2})', page, "日"),
    )
    date = to_date(date_text)
    snow = [(to_cm(first(r'lcl-open-item__ttl">積雪</dt>\s*<dd[^>]*>(.*?)</dd>', page, "積雪")), date)]
    marks = okuibuki_course_marks(page)

    if word_state(word, {"OPEN": FULL, "CLOSE": CLOSED, "CLOSED": CLOSED}, units=False) == CLOSED:
        return report(CLOSED, snow, date, (0, len(marks)))

    counts = tally([okuibuki_word(mark) for mark in marks], OKUIBUKI_COURSE_WORDS)
    if judge(*counts) == CLOSED:
        raise Unreadable("OPEN の日なのにコースの印がひとつもない")
    return report(judge(*counts), snow, date, course_pair(*counts))


def biwako_word(cell, remark):
    """琵琶湖バレイの2番目の欄 → 言葉。営業が始まると、状態の代わりに
    「8:30～16:20」（滑れる時間）か「---」（滑れない。備考に CLOSED）が書かれる"""
    word = plain(cell)
    if re.search(r"\d{1,2}:\d{2}", word):
        return "一部オープン" if "一部" in plain(remark) else "オープン"
    if re.fullmatch(r"[-–—―ー]+", word):
        return "クローズ"
    return word


def read_biwako(page):
    """琵琶湖バレイ：コース営業情報の表と、「本日の情報」の文章に書かれた積雪。
    シーズン前は状態の欄が空になる（＝まだ営業していない）"""
    page = squeeze(page)
    # 表の番号（tablepress-5）が変わっても、「コース営業情報」の見出しのすぐ後の表を使えるように
    found = (re.search(r'(<table id="tablepress-5".*?</table>)', page)
             or re.search(r"コース営業情報\s*</summary>.*?(<table.*?</table>)", page))
    if not found:
        raise Unreadable("コースの表が見つからない")
    table = found.group(1)
    words = []
    for row in re.findall(r"<tr.*?</tr>", table):
        cells = re.findall(r'<td class="column-\d+">(.*?)</td>', row) + ["", ""]  # コース名・状態か時間・備考
        name = plain(cells[0])
        if "◇" in name:
            break  # ここから下はスノーパークなど（ゲレンデのコースではない）
        if name and not BIWAKO_SKIP_ROWS.search(name):
            words.append(biwako_word(cells[1], cells[2]))
    counts = tally(words, BIWAKO_WORDS)
    status = judge(*counts)
    date = to_date(first(r'up_date_time">(.*?)</div>', page, "更新日時"))

    snow = []
    if status != CLOSED:
        today_text = plain(first(r"today__scroll-area(.*?)up_date_time", page, "本日の情報"))
        found = re.search(r"積雪\s*:?\s*(\d+)\s*(?:cm|センチ)", today_text)
        if found:
            snow.append((int(found.group(1)), date))
    return report(status, snow, date, course_pair(*counts))


# ---------------------------------------------------------
# 白馬の各スキー場の公式ページ（コースの一覧）。滑走可否とコース数はここから決める。
# 戻り値は ((滑れる数, 一部だけ滑れる数, 滑れない数), 更新日)
# ---------------------------------------------------------

def read_happo_courses(text):
    """白馬八方尾根：公式ページの地図のデータから、コース1本ごとの状態（open・partial・closed など）を数える"""
    courses = [area for area in read_json(text)["areas"] if area["type"] == "course" and area["openStatus"]]
    counts = tally([course["openStatus"] for course in courses], HAPPO_COURSE_WORDS)
    updated = max(course["updatedAt"] for course in courses)  # 世界標準時（例：2026-12-27T01:20:46.000000Z）
    return counts, dt.datetime.fromisoformat(updated.replace("Z", "+00:00")).astimezone(JST).date()


def tsugaike_open_courses(lines):
    """栂池のお知らせの「★滑走可能コース」の下に並ぶ「・栂の森ゲレンデ」などを読む。
    戻り値は {コースの名前: 状態}（「ハンの木コース上部」のように一部だけなら PARTIAL）。一覧が無ければ空"""
    courses = {}
    in_list = False
    for line in lines:
        if in_list and line.startswith("・"):
            names = TSUGAIKE_COURSE.findall(re.sub(r"\([^()]*\)", "", line))  # かっこの中の注意書きは数えない
            if not names and not TSUGAIKE_NOT_COURSES.search(line):
                raise Unreadable(f"知らないコース「{line}」")
            for name in names:
                courses[name] = PARTIAL if re.search(r"[上中下]部|一部|まで", line) else FULL
        elif courses:
            break  # 一覧はここで終わり
        else:
            in_list = bool(re.search(r"滑走可能な?コース", line))
    return courses


def read_tsugaike_courses(feed, today):
    """栂池高原：公式サイトのお知らせ（新しい順）から「滑走可能コース」の一覧を探して、公式の10コースのうち何コースかを数える"""
    for item in re.findall(r"<item>(.*?)</item>", squeeze(feed)):
        posted = first(r"<pubDate>(.*?)</pubDate>", item, "お知らせの日付")  # 例：Sun, 27 Dec 2026 13:15:00 +0000
        date = email.utils.parsedate_to_datetime(posted).astimezone(JST).date()
        if (today - date).days > TSUGAIKE_NOTICE_DAYS:
            break
        body = first(r"<content:encoded>(.*?)</content:encoded>", item, "お知らせの本文")
        states = list(tsugaike_open_courses(text_lines(body)).values())
        if states:
            closed = len(TSUGAIKE_COURSES) - len(states)
            return (states.count(FULL), states.count(PARTIAL), closed), date
        title = plain(first(r"<title>(.*?)</title>", item, "お知らせの題名"))
        if re.search(r"営業(案内|時間|について)", title):
            break  # いちばん新しい営業案内に一覧が無ければ、もっと古いお知らせの一覧は使わない
    raise Unreadable("「滑走可能コース」が書かれた新しいお知らせがない")


def read_iwatake_courses(page):
    """白馬岩岳：マウンテンサイドとビレッジサイドのコース表を数える（クロスカントリーコースは数えない）"""
    page = squeeze(page)
    words = []
    for table_id in ("course_states_list_mountain", "course_states_list_village"):
        table = first(rf'<table[^>]*id="{table_id}"(.*?)</table>', page, "コースの表")
        for row in re.findall(r"<tr>(.*?)</tr>", table):
            state = re.search(r'<td class="course_state (\w+)">', row)
            if state and "クロスカントリー" not in row:
                words.append(state.group(1))
    date = to_date(first(r'course_update_data">(.*?)</span>', page, "更新日"))
    return tally(words, IWATAKE_COURSE_CLASSES), date


def read_goryu_courses(page):
    """白馬47＆五竜：五竜の公式ページにある、アルプス平/とおみ・いいもり・Hakuba47 の3つの表を合わせて数える。
    （Hakuba47 の公式ページの表は、開いた後にブラウザの中で中身が埋まる仕組みなので、このプログラムでは読めない）"""
    blocks = squeeze(page).split("c-status-table__heading")[1:]
    if len(blocks) < 3:
        raise Unreadable("コースの表が足りない")
    full = partial = closed = 0
    oldest_open = None  # 滑れるコースがある表のうち、いちばん古い更新日
    for block in blocks:
        date = to_date(first(r'c-status-table__update">(.*?)</p>', block, "更新日"))
        rows = re.findall(r'<td>((?:(?!</?td).)*)</td>\s*<td>\s*<p class="status[^"]*">(.*?)</p>', block)
        words = [word for name, word in rows if not GORYU_SKIP_ROWS.search(plain(name))]
        here_full, here_partial, here_closed = tally(words, GORYU_COURSE_WORDS)
        full += here_full
        partial += here_partial
        closed += here_closed
        if (here_full or here_partial) and (oldest_open is None or date < oldest_open):
            oldest_open = date
    return (full, partial, closed), oldest_open


def read_cortina_courses(page, today):
    """白馬コルチナ：トップページの「コース 15 / 16」。日付は月/日しか書かれていない"""
    page = squeeze(page)
    count = plain(first(r'<p class="sst">コース</p>\s*<p class="now">(.*?)</p>', page, "コース数"))
    found = re.fullmatch(r"(\d+)\s*/\s*(\d+)", count)
    if not found:
        raise Unreadable(f"コース数の形が違う「{count}」")
    date = to_date(first(r'<p class="day">\s*(\d{1,2}/\d{1,2})', page, "日付"), today)
    can_ski, total = int(found.group(1)), int(found.group(2))
    return (can_ski, 0, total - can_ski), date


# ---------------------------------------------------------
# 白馬の各スキー場の積雪（ふもと〜山頂のいくつかの地点）。戻り値は [(積雪cm, 更新日), ...]
# 表には「いちばん少ない地点〜いちばん多い地点」（例：0〜100cm）で出す
# ---------------------------------------------------------

def read_happo_snow(page):
    """白馬八方尾根：トップページの黒菱（1,680m）・兎平（1,400m）・ゴンドラ山麓駅（770m）。地点ごとに更新日時がある"""
    points = re.findall(r'condition-data">(.*?)<div class="update">\s*Update at\s*([^<]*)</div>', squeeze(page))
    if not points:
        raise Unreadable("積雪の地点が見つからない")
    return [(to_cm(first(r'<span class="label">積雪</span>\s*<strong>(.*?)</strong>', block, "積雪")), to_date(when))
            for block, when in points]


def read_goryu_snow(top, slope):
    """白馬五竜：トップページのアルプス平・とおみ・いいもり。
    トップページには更新日時が無いので、ゲレンデ状況のページの、いちばん新しい更新日時を使う"""
    points = re.findall(r'<p class="pos">[^<]*</p>.*?<dt>積雪：</dt>\s*<dd>(.*?)</dd>', squeeze(top))
    if not points:
        raise Unreadable("積雪の地点が見つからない")
    dates = [to_date(when) for when in re.findall(r'c-status-table__update">(.*?)</p>', squeeze(slope))]
    dates = [date for date in dates if date]
    if not dates:
        raise Unreadable("更新日時が分からない")
    return [(to_cm(value), max(dates)) for value in points]


def read_iwatake_snow(page):
    """白馬岩岳：ウインターのページの山頂・山麓"""
    page = squeeze(page)
    date = to_date(first(r'snow_update_data">(.*?)</span>', page, "更新日時"))
    values = re.findall(r'<dd class="snow_cover_state[^"]*">(.*?)</dd>', page)
    if not values:
        raise Unreadable("積雪の地点が見つからない")
    return [(to_cm(value), date) for value in values]


def read_tsugaike_snow(page, today):
    """栂池高原：トップページの山頂駅・山麓駅。日付は「12/27」のように月と日だけ"""
    page = squeeze(page)
    date = to_date(plain(first(r'class="mv__weather__date[^"]*">(.*?)</div>', page, "日付")), today)
    if date is None:
        raise Unreadable("日付が書かれていない")
    block = first(r'class="mv__weather__stats__item --snow">(.*?)</ul>', page, "積雪")
    return [(to_cm(value), date) for value in re.findall(r'<span class="num">(.*?)</span>', block)]


# ---------------------------------------------------------
# 天気と最高・最低気温（Open-Meteo の予報。気象庁などの予報をもとにした、無料の天気予報サービス）
# 10か所まとめて1回で読む。気温は各スキー場のゲレンデの中ほどの高さの予報
# ---------------------------------------------------------

WEATHER_API = "https://api.open-meteo.com/v1/forecast"
# 今日から何日分の予報を保存するか。GitHub の実行は何時間も遅れることがあるので、
# 日付が変わってまだ実行されていなくても、前の日に保存した「今日の予報」をページに出せるようにする
WEATHER_DAYS = 3

# 天気の番号（世界気象機関 WMO の決まり）→ (表示する言葉, 記号の名前)。その日のいちばん悪い天気。
# 記号はページ側（script.js）が描く：snow は「❄」、ほかは線だけのアイコン
WEATHER_CODES = {
    0: ("快晴", "sun"), 1: ("晴れ", "sun"), 2: ("晴れ時々くもり", "cloud-sun"), 3: ("くもり", "cloud"),
    45: ("霧", "fog"), 48: ("霧", "fog"),
    51: ("霧雨", "drizzle"), 53: ("霧雨", "drizzle"), 55: ("霧雨", "drizzle"),
    56: ("着氷性の霧雨", "drizzle"), 57: ("着氷性の霧雨", "drizzle"),
    61: ("小雨", "rain"), 63: ("雨", "rain"), 65: ("強い雨", "rain"), 66: ("着氷性の雨", "rain"), 67: ("着氷性の雨", "rain"),
    71: ("小雪", "snow"), 73: ("雪", "snow"), 75: ("大雪", "snow"), 77: ("霧雪", "snow"),
    80: ("にわか雨", "rain"), 81: ("にわか雨", "rain"), 82: ("激しいにわか雨", "rain"),
    85: ("にわか雪", "snow"), 86: ("強いにわか雪", "snow"),
    95: ("雷雨", "thunder"), 96: ("雷雨・ひょう", "thunder"), 97: ("激しい雷雨", "thunder"), 99: ("雷雨・ひょう", "thunder"),
}


def weather_url():
    """10か所の予報をまとめて頼むURL（場所の順番は RESORTS と同じ）"""
    points = [resort["weather"] for resort in RESORTS]
    query = urllib.parse.urlencode({
        "latitude": ",".join(str(lat) for lat, _, _ in points),
        "longitude": ",".join(str(lon) for _, lon, _ in points),
        "elevation": ",".join(str(height) for _, _, height in points),
        "daily": "weather_code,temperature_2m_max,temperature_2m_min",
        "timezone": "Asia/Tokyo",
        "forecast_days": WEATHER_DAYS,
    }, safe=",/")
    return f"{WEATHER_API}?{query}"


def read_weather(page, today):
    """予報 → {スキー場のid: [{"date", "label", "icon", "max", "min"}, ...]}（今日から WEATHER_DAYS 日分）。
    読めない日は飛ばし、1日も読めないスキー場は入れない"""
    data = json.loads(page)
    if isinstance(data, dict):
        data = [data]
    if len(data) != len(RESORTS):
        raise Unreadable(f"予報の数（{len(data)}）がスキー場の数と合わない")
    result = {}
    for resort, item in zip(RESORTS, data):
        daily = item["daily"]
        if daily["time"][0] != today.isoformat():
            raise Unreadable(f"今日（{today}）の予報ではない（{daily['time'][0]}）")
        days = []
        each_day = zip(daily["time"], daily["weather_code"], daily["temperature_2m_max"], daily["temperature_2m_min"])
        for date, code, high, low in list(each_day)[:WEATHER_DAYS]:
            if code not in WEATHER_CODES or high is None or low is None:
                note(f"{resort['name']}: {date} の天気の予報を読めなかった（天気の番号 {code}）")
                continue
            label, icon = WEATHER_CODES[code]
            days.append({"date": date, "label": label, "icon": icon, "max": round(high), "min": round(low)})
        if days:
            result[resort["id"]] = days
    return result


def weather_days(value):
    """保存してある予報を「日ごとのリスト」にそろえる（1日分だけ保存していたころの形にも対応）"""
    if isinstance(value, dict):
        value = [value]
    if not isinstance(value, list):
        return []
    return [day for day in value if isinstance(day, dict) and isinstance(day.get("date"), str)]


def merge_weather(new_days, before, today):
    """今回の予報を優先し、足りない日（予報が取れなかった日など）は前回保存した予報で補う。
    前回の分は今日以降の日だけ使う。1日も無ければ None"""
    by_date = {day["date"]: day for day in weather_days(before.get("weather")) if day["date"] >= today.isoformat()}
    by_date.update({day["date"]: day for day in weather_days(new_days)})
    days = [by_date[date] for date in sorted(by_date)][:WEATHER_DAYS]
    return days or None


def weather_on(days, date):
    """日ごとの予報から、その日の分を取り出す（無ければ None）"""
    return next((day for day in weather_days(days) if day["date"] == date.isoformat()), None)


def need(pages, key):
    """ページの中身を取り出す（取得に失敗していたら「読めなかった」にする）"""
    if pages.get(key) is None:
        raise Unreadable(f"{key} のページを取得できなかった")
    return pages[key]


def hakuba(slug):
    return lambda pages, today: read_hakuba(need(pages, "hakuba"), slug)


def hakuba_snow(slug):
    """白馬バレーのページの積雪（1か所だけ）。各スキー場のページが読めないときの予備"""
    return lambda pages, today: read_hakuba(need(pages, "hakuba"), slug)["snow"]


# 表に並べるスキー場（ここに書いた順番で表示する）。
# readers：積雪・滑走可否・コース数を読む（白馬の5行は白馬バレーのページ）
# own：白馬の各スキー場の公式ページ（コースの一覧）。滑走可否とコース数はこちらを優先する。
#      読めないとき（サイトのメンテナンス中など）は白馬バレーの滑走可否を使い、コース数は「—」にする
# total：全コース数。白馬バレーの滑走可否が「全面可能」か「滑走不可」の日は、これだけでコース数が決まる（10/10 か 0/10）
# snow：白馬の積雪。[(各スキー場のページの地点, 読めないときの予備), ...] を合わせて「少ない〜多い」で出す
# weather：天気と気温の予報の場所（緯度, 経度, 標高m）。標高はゲレンデの中ほど
# official：表の「公式」リンクの行き先
# pref：都道府県（トップページの表では、同じ県のスキー場をまとめて、上に県の名前を出す）
# スキー場を増やすときは、読み取りの関数を作ってここに足す。
RESORTS = [
    {
        "id": "zao", "pref": "山形県", "name": "蔵王温泉", "page": "zao.html", "official": PAGES["zao"],
        "readers": [lambda pages, today: read_zao(need(pages, "zao"))],  # 積雪は6つのエリア
        "weather": (38.16, 140.415, 1200),
    },
    {
        "id": "madarao", "pref": "長野県", "name": "斑尾高原", "page": "madarao.html", "official": PAGES["madarao_cond"],
        "readers": [read_madarao],
        "weather": (36.848, 138.32, 1100),  # 積雪は公式ページに1か所だけ
    },
    {
        "id": "shiga", "pref": "長野県", "name": "志賀高原", "page": "shiga.html",
        # 情報は PAGES["shiga"] のデータから読むが、表の「公式」リンクはこちらのページを開く
        # （リフト運行・ゲレンデ状況｜志賀高原 SHIGA KOGEN MOUNTAIN RESORT）
        "official": "https://www.shigakogen-ski.or.jp/lift/index.php",
        "readers": [lambda pages, today: read_shiga(need(pages, "shiga"))],  # 積雪は18のスキー場
        "weather": (36.715, 138.5, 1600),
    },
    {
        "id": "cortina", "pref": "長野県", "name": "白馬コルチナ", "page": "cortina.html", "official": PAGES["cortina"],
        "readers": [hakuba("cortina")],  # 公式サイトがメンテナンス中なので、積雪は白馬バレーの1か所
        "own": lambda pages, today: read_cortina_courses(need(pages, "cortina"), today),
        "weather": (36.82, 137.88, 1100),
    },
    {
        "id": "tsugaike", "pref": "長野県", "name": "栂池高原", "page": "tsugaike.html", "official": "https://www.tsugaike.gr.jp/",
        "readers": [hakuba("tsugaike")],
        "own": lambda pages, today: read_tsugaike_courses(need(pages, "tsugaike_news"), today),
        "total": len(TSUGAIKE_COURSES),
        "snow": [(lambda pages, today: read_tsugaike_snow(need(pages, "tsugaike_top"), today), hakuba_snow("tsugaike"))],
        "weather": (36.768, 137.857, 1250),
    },
    {
        "id": "iwatake", "pref": "長野県", "name": "白馬岩岳", "page": "iwatake.html", "official": PAGES["iwatake"],
        "readers": [hakuba("iwatake")],
        "own": lambda pages, today: read_iwatake_courses(need(pages, "iwatake")),
        "snow": [(lambda pages, today: read_iwatake_snow(need(pages, "iwatake_top")), hakuba_snow("iwatake"))],
        "weather": (36.722, 137.858, 1000),
    },
    {
        "id": "happo", "pref": "長野県", "name": "白馬八方尾根", "page": "happo.html",
        "official": "https://www.happo-one.jp/gelande/lift/",  # リフト運行／コース状況（地図が見られるページ）
        "readers": [hakuba("happo")],
        "own": lambda pages, today: read_happo_courses(need(pages, "happo")),
        "snow": [(lambda pages, today: read_happo_snow(need(pages, "happo_top")), hakuba_snow("happo"))],
        "weather": (36.70, 137.833, 1300),
    },
    {
        "id": "goryu", "pref": "長野県", "name": "白馬47＆五竜", "page": "goryu.html", "official": PAGES["goryu"],
        "readers": [hakuba("goryu"), hakuba("hakuba47")],
        "own": lambda pages, today: read_goryu_courses(need(pages, "goryu")),
        # 五竜の3地点と、Hakuba47（自分のページは読めないので白馬バレーの1か所）を合わせる
        "snow": [(lambda pages, today: read_goryu_snow(need(pages, "goryu_top"), need(pages, "goryu")), hakuba_snow("goryu")),
                 (hakuba_snow("hakuba47"), None)],
        "weather": (36.668, 137.833, 1200),
    },
    {
        "id": "okuibuki", "pref": "滋賀県", "name": "奥伊吹", "page": "okuibuki.html", "official": PAGES["okuibuki"],
        "readers": [lambda pages, today: read_okuibuki(need(pages, "okuibuki"))],  # 積雪は1か所だけ
        "weather": (35.49, 136.42, 900),
    },
    {
        "id": "biwako", "pref": "滋賀県", "name": "琵琶湖バレイ", "page": "biwako.html", "official": PAGES["biwako"],
        "readers": [lambda pages, today: read_biwako(need(pages, "biwako"))],  # 積雪は1か所だけ
        "weather": (35.253, 135.878, 1100),
    },
]

PAGES["weather"] = weather_url()


# ---------------------------------------------------------
# ページの取得と、data/snow.js の書き出し
# ---------------------------------------------------------

def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept-Language": "ja"})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        body = response.read()
        if response.headers.get("Content-Encoding") == "gzip":  # 頼まなくても圧縮して送ってくるサイトがある（八方尾根の地図）
            body = gzip.decompress(body)
        return body.decode(response.headers.get_content_charset() or "utf-8", errors="replace")


def fetch_with_retry(key, url, waits):
    """1ページを取得する。失敗したら waits の秒数だけ待って、やり直す。戻り値は (key, ページ or None)"""
    for attempt, wait in enumerate(list(waits) + [None], start=1):
        try:
            page = fetch(url)
            print(f"取得OK {url}")
            return key, page
        except Exception as error:
            print(f"取得失敗（{attempt}回目） {url} : {error}")
            if wait is None:
                return key, None
            time.sleep(wait)


def fetch_all(keys, waits):
    """いくつかのページを同時に取得する（別々のサイトなので、待ち時間が重ならず早く終わる）"""
    with concurrent.futures.ThreadPoolExecutor(max_workers=PARALLEL) as pool:
        return dict(pool.map(lambda key: fetch_with_retry(key, PAGES[key], waits), keys))


def download_pages():
    """全ページを取得する。GitHub のコンピューターからだと、一時的に返事がないサイトがあるので、
    何回か待ってやり直し、それでもだめなページは最後にもう1回だけ試す"""
    pages = fetch_all(list(PAGES), RETRY_WAITS)
    failed = [key for key, page in pages.items() if page is None]
    if failed:
        print(f"{LAST_TRY_WAIT_SECONDS}秒待って、取得できなかったページをもう1回試す: {', '.join(failed)}")
        time.sleep(LAST_TRY_WAIT_SECONDS)
        pages.update(fetch_all(failed, []))
    for key, page in pages.items():
        if page is None:
            note(f"ページを取得できなかった: {PAGES[key]}")
    return pages


def load_saved_pages(folder):
    """テスト用：保存しておいたページ（zao.html など）を読み込む"""
    pages = {}
    for key in PAGES:
        path = os.path.join(folder, key + ".html")
        if os.path.exists(path):
            with open(path, encoding="utf-8", errors="replace") as file:
                pages[key] = file.read()
    return pages


def read_own(resort, pages, today, hakuba_status, hakuba_date):
    """白馬の各スキー場の公式ページから (状態, (滑走できるコース数, 全コース数), 更新日) を読む。
    「滑れる」という情報が古くても、白馬バレーの今の滑走可否（hakuba_status）と同じ状態なら、
    公式ページのコース数を出す（八方尾根などは、状況が変わらない日はページを更新しないため）。
    そのときの更新日は、白馬バレーの更新日（hakuba_date）にする。
    読めないときや、古くて白馬バレーとも食い違うときは None（白馬バレーの滑走可否を使う）"""
    if "total" in resort and hakuba_status in (FULL, CLOSED):
        return hakuba_status, (resort["total"] if hakuba_status == FULL else 0, resort["total"]), hakuba_date
    try:
        counts, date = resort["own"](pages, today)
        status = judge(*counts)
        fresh, _ = apply_age_rule(report(status, [], date), today)
        if fresh == UNKNOWN:
            if status != hakuba_status:
                raise Unreadable(f"公式ページの情報が古い（{date} の更新）")
            note(f"{resort['name']}: 公式ページは {date} の更新だが、白馬バレーの今の滑走可否と同じなので、そのコース数を出す")
            date = hakuba_date
        return status, course_pair(*counts), date
    except Exception as error:
        note(f"{resort['name']}: 公式ページを読めなかったので、白馬バレーの滑走可否を使う（{error}）")
        return None


def build_row(resort, pages, today):
    """スキー場1行ぶんのデータを作る。滑走可否が読めなかったら unknown にする"""
    row = {key: resort[key] for key in ("id", "pref", "name", "page", "official")}
    try:
        results = [read(pages, today) for read in resort["readers"]]
        checked = [apply_age_rule(result, today) for result in results]
        row["snow"] = snow_label([value for _, values in checked for value in values])
        status = merge_status([status for status, _ in checked])
        pair, date = results[0]["courses"], results[0]["date"]
        if any(result["status"] != UNKNOWN and status_now == UNKNOWN
               for result, (status_now, _) in zip(results, checked)) and "own" not in resort:
            note(f"{resort['name']}: 「滑れる」という情報が古い（{results[0]['date']} の更新）ので出さない")
    except Exception as error:  # 1つのスキー場の失敗で全体を止めない
        note(f"{resort['name']}: 読めなかった（{error}）")
        row["snow"] = None
        status, pair, date = UNKNOWN, None, None
    if "own" in resort:  # 白馬：滑走可否とコース数は、各スキー場の公式ページを優先する
        own = read_own(resort, pages, today, status, date)
        status, pair, date = own if own else (status, None, None)
    if "snow" in resort:  # 白馬：積雪は各スキー場のページのいくつかの地点（読めないときは白馬バレー）
        row["snow"] = snow_label(read_snow_points(resort, pages, today))
    row["status"] = status
    row["courses"] = course_label(pair, date, status, today)
    return row


def fresh_snow(reader, pages, today, name):
    """積雪の地点を読んで、新しい数字だけを返す。読めなければ []"""
    try:
        points = reader(pages, today)
    except Exception as error:
        note(f"{name}: 積雪を読めなかった（{error}）")
        return []
    return [value for value, date in points if value is not None and is_new(date, today)]


def read_snow_points(resort, pages, today):
    """各スキー場のページの地点を合わせる。ページの数字が無い・古いときは、予備（白馬バレー）を使う"""
    values = []
    for main, backup in resort["snow"]:
        found = fresh_snow(main, pages, today, resort["name"])
        if not found and backup:
            found = fresh_snow(backup, pages, today, resort["name"])
        values += found
    return values


def time_label(moment):
    """日時 → 「11月23日 7時30分」"""
    return f"{moment.month}月{moment.day}日 {moment.hour}時{moment.minute}分"


def load_previous(path):
    """前回書き出した data/snow.js を読む。戻り値は {スキー場のid: 行}（無ければ空）"""
    try:
        with open(path, encoding="utf-8") as file:
            text = file.read()
        data = json.loads(text[text.index("{"):text.rindex("}") + 1])
        return {row["id"]: row for row in data["resorts"]}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def carry_over(row, before, now):
    """今回読めなかった行に、CARRY_OVER_HOURS 時間以内に読めた前回の情報があれば、それを出す"""
    row["failures"] = before.get("failures", 0) + 1  # 何回続けて読めなかったか
    if before.get("status") in (None, UNKNOWN) or not before.get("readAt"):
        return row
    try:
        read_at = dt.datetime.fromisoformat(before["readAt"])
    except (TypeError, ValueError):
        return row
    if now - read_at > dt.timedelta(hours=CARRY_OVER_HOURS):
        return row
    for key in ("status", "snow", "courses", "readAt"):
        row[key] = before.get(key)
    row["readLabel"] = time_label(read_at)  # ページに「◯月◯日◯時◯分の情報」と出る
    return row


def build_data(pages, now, previous=None):
    previous = previous or {}
    try:  # 天気は読めなくても失敗にはしない（ページには出ないだけ）
        weather = read_weather(need(pages, "weather"), now.date())
    except Exception as error:
        note(f"天気の予報を読めなかった（{error}）")
        weather = {}
    rows = []
    for resort in RESORTS:
        row = build_row(resort, pages, now.date())
        if row["status"] == UNKNOWN:
            row = carry_over(row, previous.get(row["id"], {}), now)
        else:
            row["readAt"] = now.isoformat(timespec="seconds")
            row["failures"] = 0
        row["weather"] = merge_weather(weather.get(row["id"]), previous.get(row["id"], {}), now.date())
        rows.append(row)
    return {"updatedAt": now.isoformat(timespec="seconds"), "updatedLabel": time_label(now), "resorts": rows}


def failure_label(row):
    """読めなかった回数 → 「読めなかった」「読めなかった（2回続けて）」。読めていれば空"""
    if not row["failures"]:
        return ""
    return "読めなかった" + (f"（{row['failures']}回続けて）" if row["failures"] >= 2 else "")


def write_summary(data, path):
    """GitHub の実行結果のページに、表と「読めなかった理由」を書き出す（GitHub にログインすると見られる）"""
    lines = [f"## {data['updatedLabel']} 時点", "",
             "| スキー場 | 積雪 | 滑走可否 | コース | メモ |", "|---|---|---|---|---|"]
    for row in data["resorts"]:
        memo = failure_label(row)
        if row.get("readLabel"):
            memo += f"（{row['readLabel']}の情報を表示中）"
        lines.append(f"| {row['name']} | {row['snow'] or '—'} | {STATUS_LABELS[row['status']]} | {row['courses'] or '—'} | {memo} |")
    if PROBLEMS:
        lines += ["", "### 読めなかった理由・メモ", ""] + [f"- {problem}" for problem in PROBLEMS]
    with open(path, "a", encoding="utf-8") as file:
        file.write("\n".join(lines) + "\n")


def write_data(data, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    body = json.dumps(data, ensure_ascii=False, indent=2)
    with open(path, "w", encoding="utf-8", newline="\n") as file:
        file.write("// このファイルは tools/update_snow.py が毎日自動で書き換えます（手で直さなくてOK）\n")
        file.write(f"window.SNOW_DATA = {body};\n")


# ---------------------------------------------------------
# 積雪の記録（data/snow-history.js）。トップページの積雪グラフ用に、1日1行ずつ書き足していく。
# 1行 ＝ その日に読めた積雪（スキー場のid: [いちばん少ない地点, いちばん多い地点]）
# ---------------------------------------------------------

def snow_range(label):
    """「18〜65cm」→ [18, 65]、「70cm」→ [70, 70]、積雪が無い・読めない → None"""
    found = re.fullmatch(r"(\d+)(?:〜(\d+))?cm", label or "")
    if not found:
        return None
    low = int(found.group(1))
    return [low, int(found.group(2) or low)]


def load_history(path):
    """これまでの記録を読む。ファイルが無ければ空の記録。
    壊れていて読めないときは None（書き足すと、これまでの記録を消してしまうので）"""
    if not os.path.exists(path):
        return {"days": []}
    try:
        with open(path, encoding="utf-8") as file:
            text = file.read()
        history = json.loads(text[text.index("{", text.index("SNOW_HISTORY")):text.rindex("}") + 1])
        if not isinstance(history.get("days"), list):
            raise ValueError("days が無い")
        return history
    except (OSError, ValueError) as error:
        note(f"積雪の記録（{os.path.basename(path)}）を読めなかったので、今回は書き足さない（{error}）")
        return None


def add_to_history(history, data):
    """今回の積雪を、読み取れた日の記録に入れる（同じ日にもう一度動いたら、新しいほうで上書き）。
    前回の情報を出している行（readAt が前の日）は、その日の記録に入る＝今日の記録は作らない"""
    days = {day["date"]: day for day in history["days"]}
    for row in data["resorts"]:
        value = snow_range(row.get("snow"))
        if value is None:
            continue
        date = (row.get("readAt") or data["updatedAt"])[:10]  # 日本時間の日付（「2026-12-05」）
        days.setdefault(date, {"date": date, "snow": {}})["snow"][row["id"]] = value
    return {"days": [days[date] for date in sorted(days)]}


def write_history(history, path):
    """1日を1行にして書き出す（GitHub で見たとき、毎日1行ずつ増えていくのが分かるように）"""
    lines = [json.dumps(day, ensure_ascii=False) for day in history["days"]]
    with open(path, "w", encoding="utf-8", newline="\n") as file:
        file.write("// 積雪グラフ用の記録。tools/update_snow.py が毎日1行ずつ書き足します（手で直さなくてOK）\n")
        file.write("// 1行 ＝ その日の積雪（スキー場のid: [いちばん少ない地点, いちばん多い地点] cm）\n")
        file.write('window.SNOW_HISTORY = {"days": [\n' + ",\n".join(lines) + "\n]};\n")


def main():
    sys.stdout.reconfigure(errors="replace")  # 表示できない文字があっても止まらないように

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    parser = argparse.ArgumentParser(description="スキー場の積雪・滑走可否・コース数を読み取って data/snow.js を作る")
    parser.add_argument("--output", default=os.path.join(root, "data", "snow.js"), help="書き出すファイル")
    parser.add_argument("--from-dir", help="テスト用：ネットに行かず、このフォルダに保存したページを読む")
    parser.add_argument("--today", help="テスト用：今日の日付を YYYY-MM-DD で指定する")
    args = parser.parse_args()

    now = dt.datetime.now(JST)
    if args.today:
        now = dt.datetime.combine(dt.date.fromisoformat(args.today), dt.time(9, 17), JST)

    previous = load_previous(args.output)  # 前回の結果（読めなかったときの代わりと、続けて失敗した回数のため）
    pages = load_saved_pages(args.from_dir) if args.from_dir else download_pages()
    data = build_data(pages, now, previous)
    write_data(data, args.output)
    # 積雪グラフ用の記録（data/snow.js と同じフォルダの snow-history.js）に、今日の積雪を書き足す
    history_path = os.path.join(os.path.dirname(args.output), "snow-history.js")
    try:
        history = load_history(history_path)
        if history is not None:
            write_history(add_to_history(history, data), history_path)
    except Exception as error:  # 記録がうまくいかなくても、今日の情報（data/snow.js）の更新は止めない
        note(f"積雪の記録を書き足せなかった（{error}）")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        write_summary(data, os.environ["GITHUB_STEP_SUMMARY"])

    print(f"--- {data['updatedLabel']} 時点 ---")
    for row in data["resorts"]:
        extra = f" ※{failure_label(row)}" if row["failures"] else ""
        if row.get("readLabel"):
            extra += f"、{row['readLabel']}の情報を表示"
        weather = weather_on(row["weather"], now.date())
        weather_text = f" 天気={weather['label']} {weather['max']}℃/{weather['min']}℃" if weather else " 天気=-"
        print(f"{row['name']}: 積雪={row['snow'] or '-'} 滑走可否={row['status']} コース={row['courses'] or '-'}{weather_text}{extra}")

    repeated = [row["name"] for row in data["resorts"] if row["failures"] >= NOTIFY_AFTER_FAILURES]
    if repeated:
        print(f"{NOTIFY_AFTER_FAILURES}回続けて読めなかったスキー場: " + "、".join(repeated))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

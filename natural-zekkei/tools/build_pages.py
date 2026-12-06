"""自然の絶景集（natural-zekkei）のページを作る道具

使い方（このフォルダ natural-zekkei/tools で実行する）
  python -I build_pages.py
      ページをすべて作り直す（index.html、9つのエリアのページ、写真のある都道府県のページ pref-<県の英語名>.html）
      ・写真は都道府県ごとに1ページ。ページの中では、場所ごとに見出しと線で区切って並べる
      ・公開中（LAUNCHED = True）は、サイト全体の ../sitemap.xml の自然の絶景集の分も書きかえる
        （作り直したら、スキー場のページと一緒に GitHub に送る）
      ・最後に ../../tools/build_en.py を実行して、英語のページ（../../en/）も作り直す。
        英語の文（data-en など）は、このファイルの PLACES や、下のページの形の中にある
  python -I build_pages.py photos <場所の slug> <写真のファイル か フォルダ> ...
      写真を WebP にして ../images/<slug>/（大きい写真。長い辺 2000px）と
      ../images/<slug>/thumb/（一覧に並べる小さい写真。長い辺 800px）に入れる
      ・iPhone の HEIC もそのまま渡せる（Windows の HEIF 画像拡張機能で読む）
      ・後ろに @90 / @180 / @270 を付けると、右回りにその角度だけ回して入れる（例: 4.jpg@180）
      ・後ろに =名前 を付けると、その名前で保存する（例: 1.jpg=01）
      ・位置情報（GPS）などの撮影データは写真に入れない

場所を増やすときや文を直すときは、下の PLACES を直してから、もう一度 python -I build_pages.py を実行する。
ページ（.html）を直接直しても、次に作り直したときに元に戻るので、直すのはこのファイル。
地図の形は build_maps.py が作った maps.json から読む。
"""
import datetime
import html
import io
import json
import os
import re
import subprocess
import sys
import tempfile

from PIL import Image, ImageCms, ImageOps

sys.stdout.reconfigure(encoding='utf-8')

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.dirname(HERE)   # natural-zekkei フォルダ
ROOT = os.path.dirname(SITE)   # サイト全体（スキー場絶景集）のフォルダ

# 公開中は True（2026-12-06 に公開）。True のとき：Google の検索に出す・canonical と OGP（SNS で共有されたときの情報）を付ける・
# アクセス数を数える（GoatCounter）・題名などの「試作」を消す・../sitemap.xml の自然の絶景集の分を書きかえる
# （写真がまだないエリアのページだけは、検索に出さない）
LAUNCHED = True
SITE_URL = 'https://cho-zekkei-ski.com/natural-zekkei/'
EN_URL = 'https://cho-zekkei-ski.com/en/natural-zekkei/'   # 英語のページ（../../tools/build_en.py が作る）
SITEMAP = os.path.join(ROOT, 'sitemap.xml')
BUILD_EN = os.path.join(ROOT, 'tools', 'build_en.py')

# css/natural.css か js/natural.js を直したら 1つ増やす（ブラウザが古いファイルを使い続けないように）
NATURAL_VERSION = 4

FULL_SIZE, THUMB_SIZE = 2000, 800       # 写真の長い辺（px）
FULL_QUALITY, THUMB_QUALITY = 82, 80    # WebP の画質（0〜100）


# ---------------------------------------------------------------------------
# 場所の一覧（場所を増やす・文を直すときは、ここを直してから作り直す）
#   slug     写真のフォルダ名（images/<slug>/）と、県のページの中のその場所の印（pref-tottori.html#<slug> など）。
#            半角の英小文字・数字・ハイフン
#   pref     都道府県（日本語。例: '鳥取県'）。その都道府県のページに載る。エリアも都道府県から決まる
#   name     場所の名前（日本語, 英語）
#   lat, lon 地図の点の位置（緯度, 経度）。北緯29度より南（奄美・沖縄）は、九州エリアの下の「沖縄・奄美」の地図に置く
#   intro    場所の説明文（日本語, 英語）。県のページで、場所の名前の下に出る
#   photos   写真（ファイル名, 説明 日本語, 説明 英語）
#            県のページには、その県の場所をこの一覧の順に並べる。最初の場所の1枚目が、ページの見出しの後ろにうすく出る
#            写真がまだない場所は [] のままにすると、地図の点を押したとき「準備中」と出る
# 元の写真は OneDrive の 画像\自然の絶景集\<番号 都道府県>\ にある（どの写真を使ったかは、各場所のコメントに書く）
# ---------------------------------------------------------------------------
PLACES = [
    # ---- 中国エリア ----
    {
        'slug': 'tottori-sakyu', 'pref': '鳥取県',
        'name': ('鳥取砂丘', 'Tottori Sand Dunes'),
        'lat': 35.5409, 'lon': 134.2290,
        'intro': ('日本海に沿って東西およそ16kmにわたって広がる、日本でも指折りの大きな砂丘です。',
                  'One of the largest sand dunes in Japan, stretching about 16 km along the Sea of Japan.'),
        # 元の写真: 01＝IMG_9516、02＝IMG_9520（02 は左はしに指の影が入っていたので、左を 12.5% 切ってから WebP にした）
        'photos': [
            ('01', 'うろこ雲の空の下、日本海へと続く砂丘', 'The dunes sloping down to the Sea of Japan under a mackerel sky'),
            ('02', '緑の草が広がる砂丘のくぼ地と、青空', 'A green, grassy hollow in the dunes under a blue sky'),
        ],
    },
    {
        'slug': 'daisen-bokujo', 'pref': '鳥取県',
        'name': ('大山まきばみるくの里', 'Daisen Makiba Milk no Sato'),
        'lat': 35.3782, 'lon': 133.5102,   # OpenStreetMap の位置
        'intro': ('中国地方でいちばん高い山、大山のふもとに広がる牧場です。',
                  'A ranch spreading out at the foot of Mt. Daisen, the highest mountain in the Chugoku region.'),
        # 元の写真: 01＝IMG_9552、04＝IMG_9554、05＝IMG_9562（02・03 はチャットで送ってもらった写真）
        'photos': [
            ('01', '雲のかかった大山と、赤い屋根の建物', 'Mt. Daisen under the clouds, with red-roofed buildings'),
            ('04', '牧場に一本だけ立つ大きな木', 'A single big tree standing on the ranch'),
            ('02', '牧場の大きな木と、牛乳のびん', 'A big tree on the ranch, and a bottle of milk'),
            ('03', '広い牧草地と、うろこ雲の空', 'A wide pasture under a mackerel sky'),
            ('05', '牧草地の向こうに広がる景色と、白い雲', 'The view beyond the pasture, with white clouds'),
        ],
    },
    {
        'slug': 'yonago-jo', 'pref': '鳥取県',
        'name': ('米子城跡', 'Yonago Castle Ruins'),
        'lat': 35.4268, 'lon': 133.3236,
        'intro': ('米子の街と中海を見下ろす、湊山の上の城跡です。',
                  'Castle ruins on Mt. Minato, looking down on the town of Yonago and Lake Nakaumi.'),
        # 元の写真: 02＝IMG_9572（01 はチャットで送ってもらった写真）
        'photos': [
            ('01', '石垣と木々のあいだの、草におおわれた道', 'A grassy path between the old stone walls and the trees'),
            ('02', '屋根の下から見わたす、緑の山と街なみ', 'Green hills and the town, seen from under a roof'),
        ],
    },
    # ---- 関東エリア ----
    {
        'slug': 'skytree', 'pref': '東京都',
        'name': ('東京スカイツリー', 'Tokyo Skytree'),
        'lat': 35.7101, 'lon': 139.8107,
        'intro': ('', ''),
        'photos': [],
    },
    # ---- 関西エリア ----
    {
        'slug': 'azuchi', 'pref': '滋賀県',
        'name': ('安土・近江八幡', 'Azuchi & Omihachiman'),
        'lat': 35.1400, 'lon': 136.1200,   # だいたいの位置（安土駅と近江八幡の間）
        'intro': ('琵琶湖の東の岸にある、安土と近江八幡のあたりです。湖の向こうの山に、夕日が沈んでいきます。',
                  'The area around Azuchi and Omihachiman on the east shore of Lake Biwa, '
                  'where the sun sets behind the mountains across the lake.'),
        # 元の写真: 01＝IMG_8114、02＝IMG_8101、03＝TLYN9648、04＝IKCA5785、05＝EQSX7407、06＝IMG_8084、
        #           07＝UZXP1417、08＝PDSZ1056（IMG_8062 は人が写っているので載せていない）
        'photos': [
            ('01', '湖の向こうの山に沈む夕日', 'The sun setting behind the mountains across the lake'),
            ('02', '湖岸から見た、雲間の夕日', 'The setting sun between the clouds, seen from the lakeshore'),
            ('03', '木のシルエットと、オレンジ色に染まる湖', 'Silhouetted trees and the lake glowing orange at sunset'),
            ('04', '雲の広がる夕空と、光る湖面', 'Clouds spreading across the evening sky above the shining lake'),
            ('05', '夕焼け雲が映る湖と、水鳥', 'Sunset clouds reflected in the lake, with water birds'),
            ('06', '黄色い花の向こうに広がる、おだやかな湖', 'A calm lake beyond yellow flowers'),
            ('07', '青空の下に咲く、一面のコスモス', 'A field of cosmos flowers under the blue sky'),
            ('08', '白いコスモスと、ピンクのコスモス畑', 'A white cosmos in a field of pink cosmos'),
        ],
    },
    {
        # 滋賀県と京都府の境の山。いちばん高いところ（大比叡）が滋賀県なので、滋賀県のページに載せる
        # （01 は滋賀県側、02 のロープウェイの写真は京都府側で撮ったもの）
        'slug': 'hieizan', 'pref': '滋賀県',
        'name': ('比叡山', 'Mt. Hiei'),
        'lat': 35.0670, 'lon': 135.8380,
        'intro': ('滋賀県と京都府の境にそびえる山です。山の上からは、遠くの山なみまで見わたせます。',
                  'A mountain on the border of Shiga and Kyoto. From the top, you can see far across the mountains.'),
        # 元の写真: 01＝IMG_8676、02＝IMG_8680
        'photos': [
            ('01', '山の上の草原と、遠くまで重なる山なみ', 'A meadow on the mountain, with layers of mountains stretching far away'),
            ('02', 'ロープウェイの鉄塔と、夕日に照らされた杉の木', 'A ropeway tower and cedar trees lit by the evening sun'),
        ],
    },
]


# ---------------------------------------------------------------------------
# ページの共通部分
# ---------------------------------------------------------------------------
def esc(text):
    return html.escape(text, quote=True)


def ski_versions():
    """スキー場絶景集の index.html から、共通ファイルの ?v= の数字を読む（スキー場のページとそろえるため）"""
    with open(os.path.join(ROOT, 'index.html'), encoding='utf-8') as f:
        text = f.read()
    found = {}
    for name in ('css/style.css', 'js/i18n.js', 'js/script.js'):
        m = re.search(re.escape(name) + r'\?v=(\d+)', text)
        if not m:
            raise SystemExit('../index.html に %s?v= が見つかりません' % name)
        found[name] = m.group(1)
    return found


SKI_V = ski_versions()
NAME = ('自然の絶景集', 'Nature Vistas') if LAUNCHED else ('自然の絶景集（試作）', 'Nature Vistas (prototype)')
END = '。' if LAUNCHED else '（試作）。'
ICON = ("data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'>"
        "<text y='.9em' font-size='90'>🏞</text></svg>")
GENERATED = '    <!-- このページは tools/build_pages.py が作る。直すときは build_pages.py を直して、もう一度実行する -->\n'

# 前に JP / EN ボタンで選んだ言語とちがうページを開いたら、選んだ言語のページへすぐ移る（しくみは ../js/i18n.js）。
# 全ページ同じ（スキー場のページの <head> にあるものと1文字もちがわないようにする。ちがうと build_en.py が止まる）
LANG_SCRIPT = ("    <script>try { var s = localStorage.getItem('zekkei-lang'), h = document.documentElement, "
               "l = document.querySelector('link[rel=\"alternate\"][hreflang=\"' + s + '\"]'); "
               "if (l && s !== h.lang && location.protocol !== 'file:') { h.className += ' lang-redirect'; "
               "window.goatcounter = { no_onload: true }; "
               "location.replace(new URL(l.href).pathname + location.search + location.hash); } } catch (e) {}</script>")


def head(page, title, desc, image, index=True):
    """page: このページのファイル名。title・desc: (日本語, 英語)。image: SNS で共有されたときに出る写真。
    index: False にすると、公開中でも Google の検索に出さない（写真がまだないエリアのページ）
    英語は英語のページ（en/natural-zekkei/。../../tools/build_en.py が作る）で使う"""
    path = '' if page == 'index.html' else page
    lines = [
        '<!DOCTYPE html>',
        '<html lang="ja">',
        '<head>',
        '    <meta charset="UTF-8">',
        '    <meta name="viewport" content="width=device-width, initial-scale=1.0">',
        '    <!-- 日本語のページと英語のページ（英語は ../en/natural-zekkei/ の中。../tools/build_en.py が日本語のページから作る）。'
        'Google が、検索した人の言語に合うほうを出す。',
        '         x-default（日本語でも英語でもない人向け）は英語のページ -->',
        '    <link rel="alternate" hreflang="ja" href="%s">' % (SITE_URL + path),
        '    <link rel="alternate" hreflang="en" href="%s">' % (EN_URL + path),
        '    <link rel="alternate" hreflang="x-default" href="%s">' % (EN_URL + path),
        '    <!-- 前に JP / EN ボタンで選んだ言語とちがうページを開いたら、選んだ言語のページへすぐ移る（しくみは ../js/i18n.js） -->',
        LANG_SCRIPT,
        '    <title data-en="%s">%s</title>' % (esc(title[1]), esc(title[0])),
    ]
    if not LAUNCHED:
        lines += ['    <!-- 試作中なので Google の検索には出さない（公開するときは tools/build_pages.py の LAUNCHED を True にする） -->',
                  '    <meta name="robots" content="noindex">']
    elif not index:
        lines += ['    <!-- このエリアの写真はまだないので、Google の検索には出さない（写真を入れて作り直すと、自動で外れる） -->',
                  '    <meta name="robots" content="noindex">']
    lines.append('    <meta name="description" content="%s" data-en-content="%s">' % (esc(desc[0]), esc(desc[1])))
    if LAUNCHED:
        url = SITE_URL + path
        lines += [
            '    <!-- Google 検索や SNS で共有されたとき向けの情報 -->',
            '    <link rel="canonical" href="%s">' % url,
            '    <meta property="og:type" content="website">',
            '    <meta property="og:site_name" content="%s">' % esc(NAME[0]),
            '    <meta property="og:title" content="%s">' % esc(title[0]),
            '    <meta property="og:description" content="%s">' % esc(desc[0]),
            '    <meta property="og:url" content="%s">' % url,
            '    <meta property="og:image" content="%s">' % (SITE_URL + image),
            '    <meta property="og:locale" content="ja_JP">',
            '    <meta name="twitter:card" content="summary_large_image">',
        ]
    lines += [
        '    <link rel="icon" href="%s">' % ICON,
        '    <link rel="preconnect" href="https://fonts.googleapis.com">',
        '    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>',
        '    <link href="https://fonts.googleapis.com/css2?family=Zen+Old+Mincho:wght@600;700;900'
        '&family=Zen+Kaku+Gothic+New:wght@400;700&display=swap" rel="stylesheet">',
        '    <!-- 共通の見た目（スキー場絶景集と同じ）＋ 自然の絶景集だけの見た目。?v= はファイルを直したら増やす -->',
        '    <link rel="stylesheet" href="../css/style.css?v=%s">' % SKI_V['css/style.css'],
        '    <link rel="stylesheet" href="css/natural.css?v=%d">' % NATURAL_VERSION,
        '</head>',
    ]
    return '\n'.join(lines) + '\n'


LIGHTBOX = '''    <!-- 写真の拡大表示（ライトボックス）。ふだんは隠れていて、写真をクリックすると出てくる -->
    <div class="lightbox" id="js-lightbox" role="dialog" aria-modal="true" aria-label="写真の拡大表示" data-en-aria-label="Photo viewer">
        <button class="lightbox-btn lightbox-close" type="button" aria-label="閉じる" data-en-aria-label="Close">&times;</button>
        <button class="lightbox-btn lightbox-prev" type="button" aria-label="前の写真" data-en-aria-label="Previous photo">&#8249;</button>
        <figure class="lightbox-figure">
            <img class="lightbox-image" alt="">
            <figcaption class="lightbox-count"></figcaption>
        </figure>
        <button class="lightbox-btn lightbox-next" type="button" aria-label="次の写真" data-en-aria-label="Next photo">&#8250;</button>
    </div>
'''


def tail(kind):
    """kind: 'map'（日本地図・エリアのページ）か 'photos'（都道府県のページ）"""
    out = ['',
           '    <!-- 右はしのタブ：スキー場絶景集へ（同じタブで移動） -->',
           '    <a class="side-tab" href="../index.html" data-en="Ski resort vistas">'
           'スキー場の絶景はこちら<span class="side-tab-arrow">→</span></a>',
           '',
           '    <footer class="natural-footer">',
           '        <small class="copyright" data-en="© 2026 Ski Resort Vistas">&copy; 2026 スキー場絶景集</small>',
           '    </footer>',
           '',
           '    <!-- 「準備中」などのお知らせ -->',
           '    <div class="toast" id="js-toast" role="status" aria-live="polite"></div>',
           '']
    if kind == 'photos':
        out += [LIGHTBOX,
                '    <!-- 日本語 / 英語の切りかえ（右上の JP / EN ボタン）。jQuery より先に読み込む -->',
                '    <script src="../js/i18n.js?v=%s"></script>' % SKI_V['js/i18n.js'],
                '    <!-- 写真の一覧と拡大表示は、スキー場のページと同じしくみ（../js/script.js） -->',
                '    <script src="https://code.jquery.com/jquery-3.7.1.min.js" '
                'integrity="sha256-/JqT3SQfawRcv/BIHPThkBvs0OEvtFFmqPF/lYI/Cxo=" crossorigin="anonymous"></script>',
                '    <script src="../js/script.js?v=%s"></script>' % SKI_V['js/script.js']]
    else:
        out += ['    <!-- 日本語 / 英語の切りかえ（右上の JP / EN ボタン）と、地図の動き -->',
                '    <script src="../js/i18n.js?v=%s"></script>' % SKI_V['js/i18n.js'],
                '    <script src="js/natural.js?v=%d"></script>' % NATURAL_VERSION]
    if LAUNCHED:
        out += ['',
                '    <!-- アクセス数を数える（GoatCounter）。ネットに公開したページで開いたときだけ数えられる -->',
                '    <script data-goatcounter="https://gorouzaemon.goatcounter.com/count"',
                '            async src="https://gc.zgo.at/count.js"></script>']
    out += ['</body>', '</html>', '']
    return '\n'.join(out)


# ---------------------------------------------------------------------------
# 3種類のページ（日本地図・エリア・都道府県）
# ---------------------------------------------------------------------------
def top_page(maps, places):
    count = sum(1 for p in places if p['photos'])
    if LAUNCHED:
        sub = ('（全%dか所収録）' % count, '(Featuring %d places)' % count)
    else:
        sub = ('（試作）', '(Prototype)')
    title = ('%s｜日本地図からエリアを選ぶ' % NAME[0], '%s | Scenic photos of Japan, picked from a map' % NAME[1])
    desc = ('スキー場以外で撮った日本の絶景写真を、日本地図のエリアから選んで見られるページです' + END,
            'Photos of superb scenery across Japan, beyond ski resorts. Choose an area on the map of Japan.')
    body = '''<body class="page-top page-natural">
%(gen)s
    <!-- 1画面目：タイトル -->
    <header class="hero">
        <div class="hero-inner">
            <h1 class="site-title"><span data-en="Nature">自然の</span><span data-en="Vistas">絶景集</span></h1>
            <p class="site-subtitle" data-en="%(sub_en)s">%(sub_ja)s</p>
        </div>
        <a class="scroll-cue" href="#map" data-en="To the map">日本地図へ<span class="scroll-cue-line"></span></a>
    </header>

    <!-- 2画面目：9つのエリアに分けた日本地図（地図の形は tools/maps.json から） -->
    <main class="map-section" id="map">
        <div class="natural-map" id="js-natural-map">
%(map)s
        </div>
        <p class="map-hint" data-en="Hover over an area and it turns gold. Click it to open that area's map! (On phones, tap twice.)">エリアにカーソルを合わせると金色になります。クリックすると、そのエリアの地図が開きます！（スマホは2回タップ）</p>
    </main>
''' % dict(gen=GENERATED, sub_en=esc(sub[1]), sub_ja=sub[0], map=maps['japan'])
    return head('index.html', title, desc, 'images/hero.webp') + body + tail('map')


def prefs_table(data):
    """都道府県の一覧（maps.json から）。日本語の名前 → 番号・英語の名前・エリア・ページのファイル名"""
    return {ja: {'code': code, 'ja': ja, 'en': en, 'area': area, 'page': 'pref-%s.html' % en.lower()}
            for code, ja, en, area in data['prefs']}


def link_prefs(map_html, prefs, pages):
    """地図の県のリンク（build_maps.py が仮に書いた href="#pref-番号"）を書きかえる。
    写真のある県 → その県のページ。まだない県 → 「準備中」（data-soon。押すと js/natural.js がお知らせを出す）"""
    by_code = {pr['code']: pr for pr in prefs.values()}

    def link(m):
        pr = by_code[int(m.group(1))]
        if pr['ja'] in pages:
            return 'href="%s"' % pr['page']
        return ('href="#" data-soon data-soon-ja="%sの写真は、これから載せます。" '
                'data-soon-en="Photos from %s are coming soon."' % (pr['ja'], esc(pr['en'])))
    return re.sub(r'href="#pref-(\d+)"', link, map_html)


def on_okinawa_map(p):
    """北緯29度より南（奄美・沖縄）の場所は、九州エリアの下の「沖縄・奄美」の地図に置く"""
    return p['lat'] < 29.0


def spots_html(places, prefs):
    """地図の上の点。写真がある場所 → 県のページのその場所へ。まだない場所 → data-soon を付けて「準備中」と出す"""
    if not places:
        return ''
    out = ['', '', '                <!-- 場所の点（data-lat＝緯度、data-lon＝経度から js/natural.js が位置を決める） -->']
    for p in places:
        pr = prefs[p['pref']]
        href, soon = ('%s#%s' % (pr['page'], p['slug']), '') if p['photos'] else ('#', ' data-soon')
        out.append('                <a class="spot" href="%s"%s data-pref="%d" data-lat="%.4f" data-lon="%.4f">\n'
                   '                    <span class="spot-name" data-en="%s">%s</span>\n'
                   '                </a>' % (href, soon, pr['code'], p['lat'], p['lon'], esc(p['name'][1]), p['name'][0]))
    return '\n'.join(out)


def area_page(area, maps, prefs, pages):
    """pages: 写真のある都道府県（日本語の名前 → その県の場所のリスト）"""
    aid, ja, en = area
    in_area = sorted((pr for pr in prefs.values() if pr['area'] == aid), key=lambda pr: pr['code'])
    with_page = [pr for pr in in_area if pr['ja'] in pages]
    mine = [p for p in PLACES if prefs[p['pref']]['area'] == aid]
    title = ('%sエリア｜%s' % (ja, NAME[0]), '%s Area, Japan: Scenic Photos | %s' % (en, NAME[1]))
    desc = ('%sエリアで撮った絶景写真を、地図から選んで見られるページです' % ja + END,
            'Scenic photos taken in the %s area of Japan. Choose a place on the map.' % en)

    if len(in_area) == 1:   # 北海道エリア（北海道だけ）
        heading = ('地図から選ぶ', 'Choose on the Map')
        intro = ('%sで撮った絶景を、地図か下のボタンから見られます。' % in_area[0]['ja'],
                 'See the vistas from %s on the map or with the button below.' % in_area[0]['en'])
        hint = ('地図にカーソルを合わせると金色になります。クリックで、写真のページへ！（スマホは2回タップ）',
                'Hover over the map and it turns gold. Click it to see the photos! (On phones, tap twice.)')
    else:
        word = '県' if all(pr['ja'].endswith('県') for pr in in_area) else '都道府県'
        heading = ('%sを選ぶ' % word, 'Choose a Prefecture')
        intro = ('このエリアで撮った絶景を、%sごとにまとめています。地図の%sか、下のボタンから選んでください。' % (word, word),
                 'The vistas from this area, grouped by prefecture. Choose a prefecture on the map or a button below.')
        hint = ('%sにカーソルを合わせると金色になります。クリックで、その%sの写真のページへ！（スマホは2回タップ）' % (word, word),
                'Hover over a prefecture and it turns gold. Click it to see its photos! (On phones, tap twice.)')
    if with_page:
        hint = ('\n            <p class="natural-hint" data-en="%s The blue dots show where the photos were taken.">'
                '%s青い点は、写真を撮った場所です。</p>' % (esc(hint[1]), hint[0]))
        listing = ('\n            <ul class="area-list">\n%s\n            </ul>'
                   % '\n'.join('                <li><a href="%s" data-en="%s">%s</a></li>'
                               % (pr['page'], esc(pr['en']), pr['ja']) for pr in with_page))
    else:
        intro = ('このエリアの写真は、これから載せます。', 'Photos from this area are coming soon.')
        hint = listing = ''

    extra = ''
    if aid == 'kyushu':
        extra = ('\n\n            <h3 class="area-sub-heading" data-en="Okinawa &amp; Amami">沖縄・奄美</h3>\n'
                 '            <div class="natural-area-map area-sub-map js-natural-area-map">\n%s%s\n            </div>'
                 % (link_prefs(maps['okinawa'], prefs, pages),
                    spots_html([p for p in mine if on_okinawa_map(p)], prefs)))
    body = '''<body class="page-natural page-area">
%(gen)s
    <header class="resort-header">
        <a class="back-link" href="index.html" data-en="← Back to the map">← 日本地図にもどる</a>
        <h1 class="resort-title"><span data-en="%(en)s">%(ja)s</span><span data-en="Area">エリア</span></h1>
    </header>

    <main class="resort-main">
        <section class="resort-intro">
            <p data-en="%(intro_en)s">%(intro_ja)s</p>
        </section>

        <section class="area-map-section">
            <h2 class="gallery-heading" data-en="%(heading_en)s">%(heading_ja)s</h2>
            <!-- 地図の形は tools/maps.json から。県を押すとその県の写真のページへ -->
            <div class="natural-area-map js-natural-area-map">
%(map)s%(spots)s
            </div>%(hint)s%(listing)s%(extra)s
        </section>
    </main>
''' % dict(gen=GENERATED, en=esc(en), ja=ja, intro_en=esc(intro[1]), intro_ja=intro[0],
           heading_en=esc(heading[1]), heading_ja=heading[0], map=link_prefs(maps[aid], prefs, pages),
           spots=spots_html([p for p in mine if not on_okinawa_map(p)], prefs), hint=hint, listing=listing,
           extra=extra)
    return head('%s.html' % aid, title, desc, 'images/hero.webp', index=bool(with_page)) + body + tail('map')


def pref_page(pr, places, areas):
    """都道府県のページ。places: この県の写真のある場所（PLACES の順）。
    場所ごとに「名前＋右へ薄れていく線」の見出しで区切り（スキー場の営業情報の表の、県の見出しと同じ形）、
    その下に説明文と写真を並べる"""
    area_ja, area_en = {a[0]: (a[1], a[2]) for a in areas}[pr['area']]
    title = ('%s｜%s' % (pr['ja'], NAME[0]), '%s, Japan: Scenic Spots & Photos | %s' % (pr['en'], NAME[1]))
    desc = ('%sで撮った絶景写真を、場所ごとにまとめたページです' % pr['ja'] + END,
            'Scenic photos from %s, Japan, by place: %s.' % (pr['en'], ', '.join(p['name'][1] for p in places)))
    lead, first = places[0], places[0]['photos'][0]

    blocks = []
    for p in places:
        items = '\n'.join(
            '                        <li><a class="gallery-link" href="images/%s/%s.webp"><img src="images/%s/thumb/%s.webp" '
            'alt="%s" data-en-alt="%s" loading="lazy"></a></li>'
            % (p['slug'], stem, p['slug'], stem, esc(alt_ja), esc(alt_en)) for stem, alt_ja, alt_en in p['photos'])
        intro = ''
        if p['intro'][0]:
            intro = '\n                    <p class="place-intro" data-en="%s">%s</p>' % (esc(p['intro'][1]), p['intro'][0])
        blocks.append('''                <section class="place-block" id="%s">
                    <h3 class="place-heading" data-en="%s">%s</h3>%s
                    <ul class="gallery">
%s
                    </ul>
                </section>''' % (p['slug'], esc(p['name'][1]), p['name'][0], intro, items))

    jump = ''
    if len(places) > 1:   # 場所が2つ以上あるときは、その場所へ飛ぶボタンを上に並べる
        jump = ('\n            <ul class="area-list place-jump">\n%s\n            </ul>'
                % '\n'.join('                <li><a href="#%s" data-en="%s">%s</a></li>'
                            % (p['slug'], esc(p['name'][1]), p['name'][0]) for p in places))
    back = ('<a class="back-link" href="%s.html" data-en="← Back to the %s area">← %sエリアにもどる</a>'
            % (pr['area'], esc(area_en), area_ja))
    body = '''<body class="page-resort page-place page-pref">
%(gen)s
    <header class="resort-header">
        <!-- 見出しの後ろにうすく敷く写真（%(first_alt)s） -->
        <img class="resort-header-bg" src="images/%(slug)s/%(first)s.webp" alt="">
        %(back)s
        <h1 class="resort-title"><span data-en="%(en)s">%(ja)s</span><span data-en="Vistas!">絶景集！</span></h1>
    </header>

    <main class="resort-main">
        <!-- 写真の一覧：場所ごとに見出しと線で区切る。小さい写真（thumb）をクリックすると大きい写真を表示する
             （拡大表示では、この県の写真を上から順に全部めくれる） -->
        <section class="gallery-section">
            <h2 class="gallery-heading" data-en="Gallery">絶景ギャラリー<span class="photo-count" id="js-photo-count"></span></h2>%(jump)s
            <div class="place-blocks" id="js-gallery">
%(blocks)s
            </div>
        </section>

        <p class="back-bottom">
            %(back)s
            <a class="back-link" href="index.html" data-en="Back to the map">日本地図にもどる</a>
        </p>
    </main>
''' % dict(gen=GENERATED, first_alt=first[1], slug=lead['slug'], first=first[0], back=back, en=esc(pr['en']),
           ja=pr['ja'], jump=jump, blocks='\n\n'.join(blocks))
    return head(pr['page'], title, desc, 'images/%s/%s.webp' % (lead['slug'], first[0])) + body + tail('photos')


# ---------------------------------------------------------------------------
# ページを作る
# ---------------------------------------------------------------------------
def write(name, text):
    """ページを書く。中身が前と同じなら書かない。戻り値は「中身が変わったか」（sitemap の日付に使う）"""
    path = os.path.join(SITE, name)
    if os.path.exists(path):
        with open(path, encoding='utf-8', newline='') as f:
            if f.read() == text:
                print('same  %s' % name)
                return False
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    print('wrote %-22s %6.1f KB' % (name, len(text.encode('utf-8')) / 1024))
    return True


def update_sitemap(entries):
    """../sitemap.xml のうち、自然の絶景集の分（SITE_URL で始まる <url>）だけを書きかえる。スキー場のページの分はそのまま。
    entries: [(ページの URL, [そのページの写真の URL ...], 中身が変わったか)]
    lastmod（更新日）は、中身が変わったページだけ今日の日付にする。変わっていないページは前の日付のまま"""
    with open(SITEMAP, encoding='utf-8', newline='') as f:
        text = f.read()
    nl = '\r\n' if '\r\n' in text else '\n'
    blocks = re.findall(r'  <url>%s.*?%s  </url>%s' % (nl, nl, nl), text, re.S)
    start = text.index(blocks[0])
    end = text.index(blocks[-1]) + len(blocks[-1])
    if text[start:end] != ''.join(blocks) or text[end:].strip() != '</urlset>':
        raise SystemExit('sitemap.xml の形がいつもと違うので、書きかえませんでした（手で確かめる）')
    keep, old_dates, at = [], {}, None
    for block in blocks:
        loc = re.search(r'<loc>(.*?)</loc>', block).group(1)
        if loc.startswith(SITE_URL):
            if at is None:
                at = len(keep)   # 自然の絶景集の分は、前と同じ場所に入れる（英語のページの分より前）
            m = re.search(r'<lastmod>(.*?)</lastmod>', block)
            old_dates[loc] = m.group(1) if m else ''
        else:
            keep.append(block)
    if at is None:   # まだ1つもないとき：英語のページの分（build_en.py が書く）の前に入れる
        at = next((i for i, b in enumerate(keep) if '<loc>https://cho-zekkei-ski.com/en/' in b), len(keep))
    today = datetime.date.today().isoformat()
    new = []
    for url, images, changed in entries:
        lines = ['  <url>', '    <loc>%s</loc>' % url,
                 '    <lastmod>%s</lastmod>' % (old_dates.get(url) if old_dates.get(url) and not changed else today)]
        lines += ['    <image:image><image:loc>%s</image:loc></image:image>' % u for u in images]
        lines.append('  </url>')
        new.append(nl.join(lines) + nl)
    out = text[:start] + ''.join(keep[:at]) + ''.join(new) + ''.join(keep[at:]) + text[end:]
    if out == text:
        print('same  ../sitemap.xml')
        return
    with open(SITEMAP, 'w', encoding='utf-8', newline='') as f:
        f.write(out)
    print('wrote ../sitemap.xml（自然の絶景集の分 %dページ）' % len(entries))


def check_places(area_ids, prefs):
    seen = set()
    for p in PLACES:
        slug = p['slug']
        if (not re.fullmatch(r'[a-z0-9-]+', slug) or slug in seen or slug in area_ids or slug == 'index'
                or slug.startswith(('pref-', 'js-'))):
            raise SystemExit('slug がおかしいか、ほかと重なっています: ' + slug)
        seen.add(slug)
        if p.get('pref') not in prefs:
            raise SystemExit('pref（都道府県）がおかしいです: %s（%s）。「鳥取県」「東京都」のように書く'
                             % (p.get('pref'), slug))
        if p['photos'] and not p['intro'][0]:
            print('※ %s には説明文（intro）がありません' % slug)
        for stem, alt_ja, alt_en in p['photos']:
            for sub in ('', 'thumb'):
                path = os.path.join(SITE, 'images', slug, sub, stem + '.webp')
                if not os.path.exists(path):
                    raise SystemExit('写真がありません（先に photos で入れる）: ' + path)


def build():
    with open(os.path.join(HERE, 'maps.json'), encoding='utf-8') as f:
        data = json.load(f)
    areas, maps = data['areas'], data['maps']
    prefs = prefs_table(data)
    check_places([a[0] for a in areas], prefs)
    pages = {}   # 写真のある都道府県 → その県の場所（PLACES の順）
    for p in PLACES:
        if p['photos']:
            pages.setdefault(p['pref'], []).append(p)
    made = ['index.html']
    # sitemap.xml に載せるページ（検索に出すページだけ）：(URL, 写真の URL, 中身が変わったか)
    sitemap = [(SITE_URL, [SITE_URL + 'images/hero.webp'], write('index.html', top_page(maps, PLACES)))]
    for area in areas:
        made.append(area[0] + '.html')
        changed = write(made[-1], area_page(area, maps, prefs, pages))
        if any(prefs[name]['area'] == area[0] for name in pages):
            sitemap.append((SITE_URL + made[-1], [], changed))
    for name in sorted(pages, key=lambda n: prefs[n]['code']):
        made.append(prefs[name]['page'])
        changed = write(made[-1], pref_page(prefs[name], pages[name], areas))
        photos = [SITE_URL + 'images/%s/%s.webp' % (p['slug'], stem) for p in pages[name] for stem, _, _ in p['photos']]
        sitemap.append((SITE_URL + made[-1], photos, changed))
    update_sitemap(sitemap if LAUNCHED else [])
    others = sorted(set(f for f in os.listdir(SITE) if f.endswith('.html')) - set(made))
    if others:
        print('※ このスクリプトが作っていないページがあります（いらなくなったページなら消す）:', ', '.join(others))
    print('LAUNCHED = %s ／ スキー場と共通のファイルの ?v= %s ／ natural の ?v=%d'
          % (LAUNCHED, ', '.join('%s=%s' % kv for kv in SKI_V.items()), NATURAL_VERSION))
    # 英語のページ（../en/。スキー場のページの分も）を作り直す
    print('--- ../tools/build_en.py')
    subprocess.run([sys.executable, '-I', BUILD_EN], check=True)


# ---------------------------------------------------------------------------
# 写真を WebP にする
# ---------------------------------------------------------------------------
PHOTO_TYPES = ('.jpg', '.jpeg', '.png', '.heic', '.heif', '.webp')
TURN = {90: Image.Transpose.ROTATE_270, 180: Image.Transpose.ROTATE_180, 270: Image.Transpose.ROTATE_90}
SRGB = ImageCms.createProfile('sRGB')

# HEIC は Windows の画像のしくみ（WIC）で PNG にしてから読む。色の情報（ICC）は別のファイルに出す
HEIC_TO_PNG = r'''
Add-Type -AssemblyName PresentationCore
$in = [System.IO.File]::OpenRead($env:HEIC_IN)
try {
    $dec = [System.Windows.Media.Imaging.BitmapDecoder]::Create($in, [System.Windows.Media.Imaging.BitmapCreateOptions]::None, [System.Windows.Media.Imaging.BitmapCacheOption]::OnLoad)
    $frame = $dec.Frames[0]
    $enc = New-Object System.Windows.Media.Imaging.PngBitmapEncoder
    $enc.Frames.Add([System.Windows.Media.Imaging.BitmapFrame]::Create($frame))
    $out = [System.IO.File]::Create($env:HEIC_OUT)
    try { $enc.Save($out) } finally { $out.Close() }
    if ($frame.ColorContexts -and $frame.ColorContexts.Count -gt 0) {
        $s = $frame.ColorContexts[0].OpenProfileStream()
        $o = [System.IO.File]::Create($env:HEIC_ICC)
        try { $s.CopyTo($o) } finally { $o.Close(); $s.Close() }
    }
    $orientation = $null
    try { $orientation = $frame.Metadata.GetQuery('System.Photo.Orientation') } catch {}
    Write-Output ('orientation=' + $orientation)
} finally { $in.Close() }
'''


def open_photo(path):
    """写真を開く。戻り値は（画像, メモ）"""
    if os.path.splitext(path)[1].lower() not in ('.heic', '.heif'):
        im = Image.open(path)
        im.load()
        return ImageOps.exif_transpose(im), ''
    with tempfile.TemporaryDirectory() as tmp:
        png, icc = os.path.join(tmp, 'photo.png'), os.path.join(tmp, 'photo.icc')
        env = dict(os.environ, HEIC_IN=os.path.abspath(path), HEIC_OUT=png, HEIC_ICC=icc)
        run = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', HEIC_TO_PNG],
                             env=env, capture_output=True, text=True, errors='replace')
        if run.returncode != 0 or not os.path.exists(png):
            raise SystemExit('HEIC を読めませんでした: %s\n%s' % (path, run.stderr))
        im = Image.open(png)
        im.load()
        if os.path.exists(icc):
            with open(icc, 'rb') as f:
                im.info['icc_profile'] = f.read()
        return im, run.stdout.strip()


def to_srgb(im):
    """iPhone の写真は色の範囲が広い（Display P3）ので、ふつうの画面の色（sRGB）に直す"""
    icc = im.info.get('icc_profile')
    if im.mode not in ('RGB', 'RGBA'):
        im = im.convert('RGBA' if 'A' in im.getbands() else 'RGB')
    if icc:
        profile = ImageCms.ImageCmsProfile(io.BytesIO(icc))
        if 'srgb' not in ImageCms.getProfileDescription(profile).lower():
            im = ImageCms.profileToProfile(im, profile, SRGB, outputMode=im.mode,
                                           renderingIntent=ImageCms.Intent.RELATIVE_COLORIMETRIC)
    return im.convert('RGB')


def save_webp(im, longest, path, quality):
    small = im.copy()
    small.thumbnail((longest, longest), Image.Resampling.LANCZOS)
    small.save(path, 'WEBP', quality=quality, method=6)   # 撮影データ（GPS など）は渡さないので入らない
    return small.size


def add_photos(slug, items):
    if not re.fullmatch(r'[a-z0-9-]+', slug):
        raise SystemExit('slug は半角の英小文字・数字・ハイフンで: ' + slug)
    full_dir = os.path.join(SITE, 'images', slug)
    thumb_dir = os.path.join(full_dir, 'thumb')
    jobs = []
    for item in items:
        name = turn = None
        if '=' in item:
            item, name = item.rsplit('=', 1)
        m = re.fullmatch(r'(.*)@(90|180|270)', item)
        if m:
            item, turn = m.group(1), int(m.group(2))
        if os.path.isdir(item):
            if name:
                raise SystemExit('フォルダには =名前 を付けられません: ' + item)
            files = sorted(f for f in os.listdir(item) if os.path.splitext(f)[1].lower() in PHOTO_TYPES)
            jobs += [(os.path.join(item, f), turn, None) for f in files]
        elif os.path.isfile(item):
            jobs.append((item, turn, name))
        else:
            raise SystemExit('見つかりません: ' + item)
    os.makedirs(thumb_dir, exist_ok=True)
    for path, turn, name in jobs:
        im, note = open_photo(path)
        if turn:
            im = im.transpose(TURN[turn])
        im = to_srgb(im)
        stem = name or os.path.splitext(os.path.basename(path))[0]
        full = os.path.join(full_dir, stem + '.webp')
        size = save_webp(im, FULL_SIZE, full, FULL_QUALITY)
        save_webp(im, THUMB_SIZE, os.path.join(thumb_dir, stem + '.webp'), THUMB_QUALITY)
        print('%-14s %4dx%-4d %5.0f KB  <- %s %s' % (stem, size[0], size[1], os.path.getsize(full) / 1024,
                                                    os.path.basename(path), note))
    print('PLACES の %s の photos に、上のファイル名と写真の説明を書いてから、build_pages.py を実行する' % slug)


if __name__ == '__main__':
    if len(sys.argv) == 1:
        build()
    elif sys.argv[1] == 'photos' and len(sys.argv) >= 4:
        add_photos(sys.argv[2], sys.argv[3:])
    else:
        raise SystemExit(__doc__)

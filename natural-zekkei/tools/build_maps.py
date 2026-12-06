"""自然の絶景集（natural-zekkei）の地図の形を作る道具（地図の形を変えるときだけ使う）

使い方: python -I build_maps.py <ne_10m_admin_1_states_provinces の場所> <ne_10m_lakes の場所>
        （どちらも .shp や .dbf の拡張子なしで書く）

・地図のもとのデータは Natural Earth（パブリックドメイン）の
    ne_10m_admin_1_states_provinces（県の形）と ne_10m_lakes（湖。日本の湖は琵琶湖だけ入っている）。
  https://www.naturalearthdata.com/ からダウンロードして展開し、その場所を渡す
  （ファイルは https://naciscdn.org/naturalearth/10m/cultural/ne_10m_admin_1_states_provinces.zip と
    https://naciscdn.org/naturalearth/10m/physical/ne_10m_lakes.zip）
・湖は、日本地図では水色で上に描き、エリアの地図では陸の形に穴をあける（うしろの海の色が見える）
・エリアの地図では、県を1つずつリンク（<a class="pref-link">）にする。リンク先は仮に href="#pref-県の番号" と書いておき、
  build_pages.py が、写真のある県はその県のページへ、ない県は「準備中」に書きかえる
・できた地図（SVG）は、このフォルダの maps.json に書く。ページは build_pages.py が maps.json を読んで作る
・スキー場の日本地図の点と同じ計算（js/script.js の MAP_PROJECTION）で描くので、点の位置と地図がぴったり合う
"""
import html
import json
import math
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from ne_reader import read_dbf, read_shp  # noqa: E402

sys.stdout.reconfigure(encoding='utf-8')
ne_base, lakes_base = sys.argv[1], sys.argv[2]

# Same projection as js/script.js MAP_PROJECTION (the ski site's green map, 741 x 582 px).
P = dict(n=0.586, lon0=137.0, a=2847.1848, b=396.5492, c=792.2543,
         d=397.5101, e=-2826.0499, f=-2870.9656)


def base_xy(lon, lat):
    rad = math.pi / 180
    rho = math.tan(math.pi / 4 - lat * rad / 2) ** P['n'] / P['n']
    th = P['n'] * (lon - P['lon0']) * rad
    x, y = rho * math.sin(th), -rho * math.cos(th)
    return (P['a'] * x + P['b'] * y + P['c'], P['d'] * x + P['e'] * y + P['f'])


AREAS = [
    ('hokkaido', '北海道', 'Hokkaido', [1]),
    ('tohoku', '東北', 'Tohoku', [2, 3, 4, 5, 6, 7]),
    ('kanto', '関東', 'Kanto', [8, 9, 10, 11, 12, 13, 14]),
    ('hokuriku', '北陸', 'Hokuriku', [15, 16, 17, 18]),
    ('chubu', '中部', 'Chubu', [19, 20, 21, 22, 23]),
    ('kansai', '関西', 'Kansai', [24, 25, 26, 27, 28, 29, 30]),
    ('chugoku', '中国', 'Chugoku', [31, 32, 33, 34, 35]),
    ('shikoku', '四国', 'Shikoku', [36, 37, 38, 39]),
    ('kyushu', '九州', 'Kyushu', [40, 41, 42, 43, 44, 45, 46, 47]),
]
AREA_OF = {code: a[0] for a in AREAS for code in a[3]}

PREF_JA = ('北海道 青森県 岩手県 宮城県 秋田県 山形県 福島県 茨城県 栃木県 群馬県 埼玉県 千葉県 東京都 神奈川県 '
           '新潟県 富山県 石川県 福井県 山梨県 長野県 岐阜県 静岡県 愛知県 三重県 滋賀県 京都府 大阪府 兵庫県 '
           '奈良県 和歌山県 鳥取県 島根県 岡山県 広島県 山口県 徳島県 香川県 愛媛県 高知県 福岡県 佐賀県 '
           '長崎県 熊本県 大分県 宮崎県 鹿児島県 沖縄県').split()
PREF_EN = ('Hokkaido Aomori Iwate Miyagi Akita Yamagata Fukushima Ibaraki Tochigi Gunma Saitama Chiba Tokyo '
           'Kanagawa Niigata Toyama Ishikawa Fukui Yamanashi Nagano Gifu Shizuoka Aichi Mie Shiga Kyoto Osaka '
           'Hyogo Nara Wakayama Tottori Shimane Okayama Hiroshima Yamaguchi Tokushima Kagawa Ehime Kochi '
           'Fukuoka Saga Nagasaki Kumamoto Oita Miyazaki Kagoshima Okinawa').split()

# Area label nudges on the Japan map (base px), tuned by eye.
LABEL_NUDGE = {"chugoku": (12, 0), "kyushu": (6, 0)}

# 県の名前を置く場所（経度, 緯度）を決めておく県。ほかの県は県の形の真ん中に置く
# 滋賀県は真ん中が琵琶湖なので、湖の南の陸に置く
PREF_LABEL_AT = {25: (136.20, 34.97)}


# ---------------------------------------------------------------- data
def center(ring):
    return (sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring))


fields, rows = read_dbf(ne_base + '.dbf')
shapes = read_shp(ne_base + '.shp')
pref_rings = defaultdict(list)
for i, r in enumerate(rows):
    if r and r.get('adm0_a3') == 'JPN':
        pref_rings[int(r['iso_3166_2'][3:])].extend(shapes[i])
kuril = 0
for i, r in enumerate(rows):
    if r and r.get('adm0_a3') == 'RUS':
        for ring in shapes[i]:
            lon, lat = center(ring)
            if 145.3 < lon < 149.0 and 43.2 < lat < 45.7:   # 北方領土 (shown on the ski map too)
                pref_rings[1].append(ring)
                kuril += 1

main, inset = [], []
amami = 0
for code, rings in sorted(pref_rings.items()):
    for ring in rings:
        lon, lat = center(ring)
        if code == 13 and lat < 34.0:      # 東京: drop 御蔵島 and everything south (八丈島, 小笠原...)
            continue
        if code == 46 and lat < 30.0:      # 鹿児島: drop the tiny トカラ列島
            continue
        pts = [base_xy(x, y) for x, y in ring]
        if code == 47:                      # 沖縄 (Natural Earth also puts 奄美 here)
            if lon > 130.5:                 # 大東諸島, far east
                continue
            # 奄美の島々（与論島〜喜界島）は鹿児島県にもどす。
            # 沖縄県の北の島（伊平屋島 127.97、硫黄鳥島 128.24）は東経 128.3 より西にあるので沖縄県のまま
            if lat > 26.95 and lon > 128.3:
                inset.append((46, pts))
                amami += 1
                continue
            inset.append((code, pts))
        else:
            main.append((code, pts))
print('northern-territory rings added:', kuril, '| main rings:', len(main), '| inset rings:', len(inset),
      '| Amami rings moved to Kagoshima:', amami)


# ---------------------------------------------------------------- geometry helpers
def bbox(points):
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return min(xs), min(ys), max(xs), max(ys)


def quantize(pts, fx, fy, q):
    out = []
    for x, y in pts:
        p = (int(round((x - fx) * q)), int(round((y - fy) * q)))
        if not out or out[-1] != p:
            out.append(p)
    while len(out) > 1 and out[0] == out[-1]:
        out.pop()
    return out


def area2(pts):
    s = 0
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        s += x1 * y2 - x2 * y1
    return s


def centroid(pts):
    a = cx = cy = 0.0
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        cr = x1 * y2 - x2 * y1
        a += cr
        cx += (x1 + x2) * cr
        cy += (y1 + y2) * cr
    if abs(a) < 1e-9:
        return center(pts), 0.0
    return (cx / (3 * a), cy / (3 * a)), abs(a) / 2


def compact(d):
    return d.replace(' -', '-')


def ring_d(pts):
    x0, y0 = pts[0]
    rel, px, py = [], x0, y0
    for x, y in pts[1:]:
        rel.append('%d %d' % (x - px, y - py))
        px, py = x, y
    return compact('M%d %dl%sz' % (x0, y0, ' '.join(rel)))


def line_d(pts):
    x0, y0 = pts[0]
    rel, px, py = [], x0, y0
    for x, y in pts[1:]:
        rel.append('%d %d' % (x - px, y - py))
        px, py = x, y
    return compact('M%d %dl%s' % (x0, y0, ' '.join(rel)))


def shared_segments(rings):
    """rings: list of (owner_key, pts). Returns {segment: [owner keys]} for segments used twice."""
    owners = defaultdict(list)
    for key, pts in rings:
        n = len(pts)
        for k in range(n):
            a, b = pts[k], pts[(k + 1) % n]
            owners[(a, b) if a < b else (b, a)].append(key)
    return {s: o for s, o in owners.items() if len(o) >= 2}


def chain(segs):
    adj = defaultdict(list)
    for i, (a, b) in enumerate(segs):
        adj[a].append(i)
        adj[b].append(i)
    used = [False] * len(segs)
    lines = []
    for i in range(len(segs)):
        if used[i]:
            continue
        used[i] = True
        line = list(segs[i])
        for at_end in (True, False):
            while True:
                tip = line[-1] if at_end else line[0]
                nxt = [j for j in adj[tip] if not used[j]]
                if len(nxt) != 1:
                    break
                used[nxt[0]] = True
                a, b = segs[nxt[0]]
                other = b if a == tip else a
                if at_end:
                    line.append(other)
                else:
                    line.insert(0, other)
        lines.append(line)
    return lines


def pct(v, total):
    return '%.2f%%' % (v / total * 100)


def esc(s):
    return html.escape(s, quote=True)


def inside(pt, ring):
    x, y = pt
    c = False
    for i in range(len(ring)):
        x1, y1 = ring[i]
        x2, y2 = ring[i - 1]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


# ---------------------------------------------------------------- lakes (日本の湖は琵琶湖だけ)
# 日本の県の中にある湖だけを使う（ほかの国の湖は描かない）。
# エリアの地図で県の形に穴をあけるため、湖はその県の形と逆回りにしておく
lakes = []   # (湖のある県の番号, 地図の上の点)
lake_fields, lake_rows = read_dbf(lakes_base + '.dbf')
lake_shapes = read_shp(lakes_base + '.shp')
for i, r in enumerate(lake_rows):
    if not r or not lake_shapes[i]:
        continue
    first = lake_shapes[i][0]
    if not (122 < first[0][0] < 154 and 20 < first[0][1] < 46.5):   # 日本のまわりだけ調べる（速くするため）
        continue
    home = [(code, ring) for code, rings in pref_rings.items() for ring in rings if inside(first[0], ring)]
    if not home:
        continue
    code, ring = home[0]
    flip = (area2(first) > 0) == (area2(ring) > 0)
    for lr in lake_shapes[i]:
        lakes.append((code, [base_xy(x, y) for x, y in (lr[::-1] if flip else lr)]))
    print('lake: %s（%s）in prefecture %d' % (r.get('name_ja'), r.get('name'), code))


# ---------------------------------------------------------------- the Japan map (top page)
def build_top_map():
    q = 2.0
    # 沖縄・奄美 go into a small framed box at the top left (Sea of Japan side, which is empty).
    ib = bbox([p for _, pts in inset for p in pts])
    s, pad, cap = 0.95, 8.0, 14.0
    ox, oy = 12.0, 12.0

    def tr(p):
        return (ox + pad + (p[0] - ib[0]) * s, oy + pad + cap + (p[1] - ib[1]) * s)

    inset_t = [(code, [tr(p) for p in pts]) for code, pts in inset]
    frame_box = (ox, oy, (ib[2] - ib[0]) * s + 2 * pad, (ib[3] - ib[1]) * s + 2 * pad + cap)

    allpts = [p for _, pts in main for p in pts] + [p for _, pts in inset_t for p in pts]
    bx0, by0, bx1, by1 = bbox(allpts)
    m = 6.0
    fx, fy = min(bx0, 0.0) - m, min(by0, 0.0) - m
    fw, fh = max(bx1, 741.0) + m - fx, max(by1, 582.0) + m - fy
    W, H = int(round(fw * q)), int(round(fh * q))

    by_area = defaultdict(list)
    seg_in = []
    weights = defaultdict(lambda: [0.0, 0.0, 0.0])
    for code, pts in main:
        qp = quantize(pts, fx, fy, q)
        if len(qp) < 3 or abs(area2(qp)) < 4:
            continue
        aid = AREA_OF[code]
        by_area[aid].append(qp)
        seg_in.append(((aid, code), qp))
        (cx, cy), ar = centroid(pts)
        w = weights[aid]
        w[0] += cx * ar
        w[1] += cy * ar
        w[2] += ar
    for code, pts in inset_t:
        qp = quantize(pts, fx, fy, q)
        if len(qp) < 3 or abs(area2(qp)) < 4:
            continue
        by_area['kyushu'].append(qp)

    shared = shared_segments(seg_in)
    area_segs = [sg for sg, own in shared.items() if len({o[0] for o in own}) > 1]
    border_d = ' '.join(line_d(l) for l in chain(area_segs))
    print('top map: %dx%d units, shared segments %d, area-border segments %d'
          % (W, H, len(shared), len(area_segs)))

    out = []
    out.append('<svg class="japan-areas" viewBox="0 0 %d %d" role="group" aria-label="日本地図（エリアを選ぶ）" '
               'data-en-aria-label="Map of Japan (choose an area)">' % (W, H))
    fxq, fyq = (frame_box[0] - fx) * q, (frame_box[1] - fy) * q
    out.append('<rect class="inset-frame" x="%d" y="%d" width="%d" height="%d" rx="14" '
               'vector-effect="non-scaling-stroke"/>' % (fxq, fyq, frame_box[2] * q, frame_box[3] * q))
    for aid, ja, en, codes in AREAS:
        d = ' '.join(ring_d(r) for r in by_area[aid])
        out.append('<a class="area-link" href="%s.html" data-area="%s" aria-label="%sエリア" '
                   'data-en-aria-label="%s area"><path class="area-shape" d="%s"/></a>'
                   % (aid, aid, ja, esc(en), d))
    # 湖はエリアの上に水色で描く（カーソルやタップは、下のエリアに届く）
    lake_qp = [quantize(pts, fx, fy, q) for code, pts in lakes if code != 47]   # 沖縄の枠の中には描かない
    lake_d = ' '.join(ring_d(qp) for qp in lake_qp if len(qp) >= 3)
    if lake_d:
        out.append('<path class="lake" vector-effect="non-scaling-stroke" d="%s"/>' % lake_d)
    out.append('<path class="area-borders" vector-effect="non-scaling-stroke" d="%s"/>' % border_d)
    out.append('</svg>')

    # labels (HTML, so they stay readable on phones)
    out.append('<span class="inset-caption" style="left:%s;top:%s" data-en="Okinawa &amp; Amami">沖縄・奄美</span>'
               % (pct(frame_box[0] + 7 - fx, fw), pct(frame_box[1] + 5 - fy, fh)))
    for aid, ja, en, codes in AREAS:
        w = weights[aid]
        lx, ly = w[0] / w[2], w[1] / w[2]
        nx, ny = LABEL_NUDGE.get(aid, (0, 0))
        out.append('<span class="map-label" data-area="%s" style="left:%s;top:%s" data-en="%s">%sエリア</span>'
                   % (aid, pct(lx + nx - fx, fw), pct(ly + ny - fy, fh), esc(en), ja))
    return '\n'.join(out), sum(len(x) for x in out)


# ---------------------------------------------------------------- an area map (area pages)
def build_area_map(codes, rings_pool, area_rings=None, target_w=1400):
    """codes: prefectures drawn in green, each one a link (<a class="pref-link" href="#pref-N">).
    rings_pool: rings that may appear as context (pale green)."""
    mine = area_rings if area_rings is not None else [(c, p) for c, p in rings_pool if c in codes]
    x0, y0, x1, y1 = bbox([p for _, pts in mine for p in pts])
    w, h = x1 - x0, y1 - y0
    pad = 0.07 * max(w, h)
    x0, y0, w, h = x0 - pad, y0 - pad, w + 2 * pad, h + 2 * pad
    if w / h < 0.8:
        x0 -= (0.8 * h - w) / 2
        w = 0.8 * h
    elif w / h > 1.6:
        y0 -= (w / 1.6 - h) / 2
        h = w / 1.6
    q = target_w / w
    W, H = int(round(w * q)), int(round(h * q))

    green, pale, seg_in, labels = defaultdict(list), [], [], []   # green: 県の番号 → その県の形
    for code, pts in rings_pool if area_rings is None else mine:
        rx0, ry0, rx1, ry1 = bbox(pts)
        if rx1 < x0 - 2 or rx0 > x0 + w + 2 or ry1 < y0 - 2 or ry0 > y0 + h + 2:
            continue
        qp = quantize(pts, x0, y0, q)
        if len(qp) < 3 or abs(area2(qp)) < 8:
            continue
        if code in codes:
            green[code].append(qp)
        else:
            pale.append(qp)
        seg_in.append((code, qp))

    # 湖は、湖のある県の形（緑の県か、うすい緑）に逆回りで足して、穴をあける
    for code, pts in lakes if area_rings is None else []:
        rx0, ry0, rx1, ry1 = bbox(pts)
        if rx1 < x0 - 2 or rx0 > x0 + w + 2 or ry1 < y0 - 2 or ry0 > y0 + h + 2:
            continue
        qp = quantize(pts, x0, y0, q)
        if len(qp) >= 3 and abs(area2(qp)) >= 8:
            if code in codes:
                green[code].append(qp)
            else:
                pale.append(qp)

    shared = shared_segments(seg_in)
    border_segs = [sg for sg, own in shared.items()
                   if len(set(own)) > 1 and any(o in codes for o in own)]
    border_d = ' '.join(line_d(l) for l in chain(border_segs))

    # prefecture names at the middle of each prefecture's biggest piece
    for code in codes:
        pieces = [pts for c, pts in mine if c == code]
        if not pieces:
            continue
        if code in PREF_LABEL_AT:
            cx, cy = base_xy(*PREF_LABEL_AT[code])
        else:
            best = max(pieces, key=lambda pts: centroid(pts)[1])
            (cx, cy), _ = centroid(best)
        labels.append('<span class="pref-name" data-pref="%d" style="left:%s;top:%s" data-en="%s">%s</span>'
                      % (code, pct(cx - x0, w), pct(cy - y0, h), PREF_EN[code - 1], PREF_JA[code - 1]))

    frame = '%.2f %.2f %.2f %.2f' % (x0, y0, w, h)
    out = ['<svg viewBox="0 0 %d %d" data-frame="%s" role="group" aria-label="地図（都道府県を選ぶ）" '
           'data-en-aria-label="Map (choose a prefecture)">' % (W, H, frame)]
    if pale:
        out.append('<path class="land-context" d="%s"/>' % ' '.join(ring_d(r) for r in pale))
    # 県を1つずつリンクにする（リンク先は build_pages.py が書きかえる）
    for code in codes:
        if green[code]:
            out.append('<a class="pref-link" href="#pref-%d" data-pref="%d" aria-label="%s" data-en-aria-label="%s">'
                       '<path class="pref-shape" d="%s"/></a>'
                       % (code, code, PREF_JA[code - 1], PREF_EN[code - 1], ' '.join(ring_d(r) for r in green[code])))
    if border_d:
        out.append('<path class="pref-borders" vector-effect="non-scaling-stroke" d="%s"/>' % border_d)
    out.append('</svg>')
    out.extend(labels)
    return '\n'.join(out), (W, H)


# ---------------------------------------------------------------- write maps.json
top_html, top_len = build_top_map()
maps = {'japan': top_html}
for aid, ja, en, codes in AREAS:
    maps[aid], size = build_area_map([c for c in codes if c != 47], main)
    print('%-9s map %dx%d' % (aid, size[0], size[1]))
maps['okinawa'], size = build_area_map([46, 47], inset, area_rings=inset, target_w=1200)   # 奄美は鹿児島県
print('okinawa   map %dx%d' % size)

data = {'areas': [[aid, ja, en] for aid, ja, en, codes in AREAS],
        # 都道府県の一覧：[番号, 日本語, 英語, エリア]
        'prefs': [[code, PREF_JA[code - 1], PREF_EN[code - 1], AREA_OF[code]] for code in range(1, 48)],
        'maps': maps}
out_path = os.path.join(HERE, 'maps.json')
with open(out_path, 'w', encoding='utf-8', newline='\n') as f:
    json.dump(data, f, ensure_ascii=False, indent=1)
    f.write('\n')
print('wrote maps.json  %.1f KB' % (os.path.getsize(out_path) / 1024))

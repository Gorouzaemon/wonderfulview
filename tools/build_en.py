"""英語のページ（en/ フォルダ）を作る道具

使い方（サイトのフォルダで実行する）
  python -I tools/build_en.py

・日本語のページ（いちばん上の *.html と natural-zekkei/*.html）を読んで、同じ形の英語のページを en/ の中に作る
    例: madarao.html → en/madarao.html、natural-zekkei/kansai.html → en/natural-zekkei/kansai.html
  英語のページの URL は https://cho-zekkei-ski.com/en/… になる（同じドメインの中なので、検索の評価も分かれない）
・英語は、日本語のページの HTML に書いてある印から取る（右上の JP / EN ボタンを作る js/i18n.js の説明と同じ印）
    data-en="英語"              その要素の文字（すぐ中にある、空白でない最初の文字。中の <span> などはそのまま）
    data-en-alt="英語"          写真の説明（alt）
    data-en-aria-label="英語"   読み上げソフト用の名前（aria-label）
    data-en-value="…"           フォームの隠し欄の値
    data-en-content="英語"      <meta> の中身（Google の検索結果に出る説明文 description など）
  og:title・og:description（SNS で共有されたときの題名と説明）は、<title> と description の英語をそのまま使う
・<html lang="en">。canonical と og:url は英語のページの URL、og:locale は en_US にする
・写真・CSS・JS・データは日本語のページと同じファイルを使う（en/ にはコピーしない。パスを ../ 付きに直す）。
  ページどうしのリンク（madarao.html、natural-zekkei/ など）は、en/ の中の英語のページを指したままにする
・日本語のページの <head> には、英語のページへの印（<link rel="alternate" hreflang>）と、
  前に選んだ言語のページへ移る小さなスクリプトが要る（ないと止まって知らせる）
・../sitemap.xml の英語のページの分（https://cho-zekkei-ski.com/en/ で始まる <url>）も書きかえる。
  載せるのは、日本語のページが sitemap に載っているページだけ（Google の検索に出さないページは載せない）
・英語にしわすれた日本語（見える文字・alt など）が残っていたら、最後に「※」で知らせる

日本語のページ（文・写真・?v= など）を直したら、これを実行して英語のページも作り直してから GitHub に送る。
自然の絶景集の natural-zekkei/tools/build_pages.py は、最後にこれを自動で実行する。
英語のページ（en/ の中）は直接直さない（次に作り直したときに元に戻る）。
"""
import datetime
import html
import os
import posixpath
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)                   # サイト全体のフォルダ
SITE_URL = 'https://cho-zekkei-ski.com/'
EN = 'en'                                      # 英語のページを入れるフォルダ
FOLDERS = ['', 'natural-zekkei']               # 日本語のページがあるフォルダ（'' はいちばん上）
SITEMAP = os.path.join(ROOT, 'sitemap.xml')

# og:site_name の英語（data-en-content がないとき）
SITE_NAMES = {'スキー場絶景集': 'Ski Resort Vistas', '自然の絶景集': 'Nature Vistas'}

ATTR_TARGETS = ('alt', 'aria-label', 'value', 'content', 'title', 'placeholder')  # data-en-◯◯ で英語にできる属性
URL_ATTRS = ('href', 'src', 'action', 'poster', 'xlink:href')                    # 中身が URL の属性
VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}
RAW = ('script', 'style')          # 中身をそのまま写す
RCDATA = ('title', 'textarea')     # 中身は文字だけ
JAPANESE = re.compile(r'[　-〿぀-ヿ㐀-鿿豈-﫿＀-￯]')
SCHEME = re.compile(r'^[A-Za-z][A-Za-z0-9+.-]*:')

TAG = re.compile(r'''<(/?)([A-Za-z][\w:.-]*)((?:\s+[^\s"'<>/=]+(?:\s*=\s*(?:"[^"]*"|'[^']*'|[^\s"'<>=`]+))?)*)(\s*/?)>''')
ATTR = re.compile(r'''(\s+)([^\s"'<>/=]+)(?:(\s*=\s*)(?:"([^"]*)"|'([^']*)'|([^\s"'<>=`]+)))?''')


def esc_attr(text):
    return text.replace('&', '&amp;').replace('"', '&quot;').replace('<', '&lt;').replace('>', '&gt;')


def esc_text(text):
    return text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def short(text, n=60):
    text = ' '.join(text.split())
    return text if len(text) <= n else text[:n] + '…'


def page_url(page, en=False):
    """ページ（'madarao.html'、'natural-zekkei/index.html' など）の URL。index.html はフォルダの形（…/）にする"""
    path = page[:-len('index.html')] if posixpath.basename(page) == 'index.html' else page
    return SITE_URL + (EN + '/' if en else '') + path


def url_page(url):
    """page_url の逆（sitemap の URL → ページ）"""
    path = url[len(SITE_URL):]
    return path + 'index.html' if path == '' or path.endswith('/') else path


class Attr:
    """タグの中の属性1つ。元の書き方（空白・引用符）を覚えておき、変えたところだけ書きかえる"""

    def __init__(self, m):
        self.ws, self.name, self.eq = m.group(1), m.group(2), m.group(3) or ''
        if m.group(4) is not None:
            self.quote, self.raw = '"', m.group(4)
        elif m.group(5) is not None:
            self.quote, self.raw = "'", m.group(5)
        elif m.group(6) is not None:
            self.quote, self.raw = '', m.group(6)
        else:
            self.quote, self.raw = None, None   # 値のない属性（async など）
        self.drop = False

    @property
    def key(self):
        return self.name.lower()

    def value(self):
        return None if self.raw is None else html.unescape(self.raw)

    def set(self, value):
        self.eq, self.quote, self.raw = self.eq or '=', '"', esc_attr(value)

    def text(self):
        if self.drop:
            return ''
        if self.raw is None:
            return self.ws + self.name
        return '%s%s%s%s%s%s' % (self.ws, self.name, self.eq, self.quote, self.raw, self.quote)


class Element:
    def __init__(self, name, en):
        self.name, self.en, self.done = name, en, False


class Page:
    """日本語のページ1つから英語のページを作る"""

    def __init__(self, page, pages):
        self.page = page
        self.pages = pages
        self.ja_dir = posixpath.dirname(page) or '.'
        self.en_dir = posixpath.join(EN, posixpath.dirname(page)) if posixpath.dirname(page) else EN
        self.errors, self.warnings = [], []
        self.stack = []
        self.title = None            # (日本語, 英語)
        self.desc = None             # (日本語, 英語)
        self.alternates = {}
        self.lang_script = None
        self.nl = '\n'

    def error(self, msg):
        self.errors.append('%s: %s' % (self.page, msg))

    def warn(self, msg):
        self.warnings.append('%s: %s' % (self.page, msg))

    # ---- URL ----
    def rewrite(self, url, where):
        """日本語のページから見た URL を、英語のページから見た URL にする"""
        if not url or url.startswith(('#', '//')) or SCHEME.match(url):
            return url
        m = re.match(r'([^?#]*)(.*)', url, re.S)
        path, rest = m.group(1), m.group(2)
        if not path:
            return url
        if path.startswith('/'):
            target = posixpath.normpath(path.lstrip('/') or '.')
        else:
            target = posixpath.normpath(posixpath.join(self.ja_dir, path))
        if target == '.':
            target = ''
        if target.startswith('..'):
            self.error('サイトの外を指す %s="%s"' % (where, url))
            return url
        is_dir = path.endswith('/') or target == ''
        page = posixpath.join(target, 'index.html') if is_dir else target
        if page in self.pages:
            # ほかのページへのリンク → 英語のページへ（en/ の中のまま）
            new = posixpath.relpath(posixpath.join(EN, target) if target else EN, self.en_dir)
            if is_dir:
                new = './' if new == '.' else new + '/'
        else:
            # 写真・CSS・JS など → 日本語のページと同じファイル
            if not os.path.isfile(os.path.join(ROOT, *target.split('/'))):
                self.error('ファイルが見つからない %s="%s"' % (where, url))
            new = posixpath.relpath(target, self.en_dir)
        return new + rest

    # ---- タグ ----
    def start_tag(self, m):
        name = m.group(2).lower()
        attrs = [Attr(a) for a in ATTR.finditer(m.group(3))]
        if ''.join(a.text() for a in attrs) != m.group(3):
            self.error('読めないタグ: %s' % short(m.group(0)))
        orig = {a.key: a.value() for a in attrs}
        by = {a.key: a for a in attrs}
        en_text = None
        en_attrs = set()
        for a in attrs:
            if a.key == 'data-en':
                en_text = a.value()
                a.drop = True
            elif a.key.startswith('data-en-'):
                target = a.key[len('data-en-'):]
                if target not in ATTR_TARGETS:
                    self.error('この印は使えない: %s' % a.name)
                    continue
                en_attrs.add(target)
                if target in by:
                    by[target].set(a.value())
                    a.drop = True
                else:   # 日本語のほうに元の属性がないとき：この印をその属性に書きかえる
                    a.name = target
                    a.set(a.value())
                    by[target] = a
        if en_text is not None and (name in VOID or m.group(4).strip()):
            self.error('中に文字を入れられないタグに data-en がある: %s' % short(m.group(0)))

        if name == 'html':
            if 'lang' in by:
                by['lang'].set('en')
            else:
                self.error('<html> に lang がない')
            if 'class' in by:   # CSS の html.lang-en（英語のときの見た目の調整）が効くように
                by['class'].set((by['class'].value() + ' lang-en').strip())
            else:
                attrs.append(Attr(ATTR.match(' class="lang-en"')))
        elif name == 'meta':
            self.meta(by, orig, en_attrs)
        elif name == 'link' and (orig.get('rel') or '').lower() == 'canonical':
            if orig.get('href') != page_url(self.page):
                self.error('canonical が %s でない: %s' % (page_url(self.page), orig.get('href')))
            by['href'].set(page_url(self.page, en=True))
        elif name == 'link' and (orig.get('rel') or '').lower() == 'alternate' and 'hreflang' in orig:
            self.alternates[orig['hreflang']] = orig.get('href')
        else:
            for key in URL_ATTRS:
                if key in by and by[key].raw is not None:
                    new = self.rewrite(by[key].value(), key)
                    if new != by[key].value():
                        by[key].set(new)
        if 'srcset' in by:
            self.error('srcset には対応していない（build_en.py を直す）')
        if 'url(' in (orig.get('style') or ''):
            self.error('style の中の url() には対応していない（build_en.py を直す）')

        # 英語にしわすれた日本語
        for key in ('alt', 'title', 'aria-label', 'placeholder'):
            if key in by and JAPANESE.search(by[key].value() or ''):
                self.warn('%s が日本語のまま: %s' % (key, short(by[key].value())))
        if 'value' in by and (orig.get('type') or '').lower() != 'hidden' and JAPANESE.search(by['value'].value() or ''):
            self.warn('value が日本語のまま: %s' % short(by['value'].value()))

        tag = '<%s%s%s>' % (m.group(2), ''.join(a.text() for a in attrs), m.group(4))
        if name == 'body':
            tag += ('%s    <!-- 英語のページ。tools/build_en.py が日本語のページ（%s）から作る。直すときは日本語のページ'
                    '（英語は data-en など）を直して、python -I tools/build_en.py を実行する -->'
                    % (self.nl, posixpath.relpath(self.page, self.en_dir)))
        element = None
        if name not in VOID and not m.group(4).strip():
            element = Element(name, en_text)
        return name, tag, element

    def meta(self, by, orig, en_attrs):
        kind = (orig.get('name') or orig.get('property') or '').lower()
        content = orig.get('content')
        if kind == 'description':
            if 'content' not in en_attrs:
                self.error('<meta name="description"> に英語（data-en-content）がない')
            self.desc = (content, by['content'].value())
        elif kind == 'og:title' and 'content' not in en_attrs:
            if not self.title or content != self.title[0]:
                self.error('og:title が <title> とちがうので、data-en-content が要る')
            else:
                by['content'].set(self.title[1])
        elif kind == 'og:description' and 'content' not in en_attrs:
            if not self.desc or content != self.desc[0]:
                self.error('og:description が description とちがうので、data-en-content が要る')
            else:
                by['content'].set(self.desc[1])
        elif kind == 'og:site_name' and 'content' not in en_attrs:
            if content not in SITE_NAMES:
                self.error('og:site_name の英語がわからない（data-en-content を付ける）: %s' % content)
            else:
                by['content'].set(SITE_NAMES[content])
        elif kind == 'og:locale':
            by['content'].set('en_US')
        elif kind == 'og:url':
            if content != page_url(self.page):
                self.error('og:url が %s でない: %s' % (page_url(self.page), content))
            by['content'].set(page_url(self.page, en=True))
        if kind in ('description', 'og:title', 'og:description', 'og:site_name', 'twitter:title', 'twitter:description'):
            if JAPANESE.search(by['content'].value() or ''):
                self.warn('<meta %s> が日本語のまま' % kind)

    def end_tag(self, name):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i].name == name:
                self.check_done(self.stack[i:])
                del self.stack[i:]
                return

    def check_done(self, elements):
        for el in elements:
            if el.en is not None and not el.done:
                self.warn('data-en="%s" の英語を入れる文字がない（<%s>）' % (short(el.en, 40), el.name))

    def text(self, text, element=None):
        el = element or (self.stack[-1] if self.stack else None)
        if el is not None and el.en is not None and not el.done and text.strip():
            el.done = True   # js/i18n.js と同じく、文字のかたまりをまるごと英語にする
            if el.name == 'title':
                self.title = (html.unescape(text).strip(), el.en)
            return esc_text(el.en)
        if JAPANESE.search(text):
            self.warn('日本語のまま: %s' % short(html.unescape(text)))
        return text

    # ---- ページ全体 ----
    def build(self, src):
        self.nl = '\r\n' if '\r\n' in src else '\n'
        out, pos, n = [], 0, len(src)
        while pos < n:
            if src.startswith('<!--', pos):
                end = src.find('-->', pos + 4)
                if end < 0:
                    self.error('<!-- が閉じていない')
                    end = n - 3
                out.append(src[pos:end + 3])
                pos = end + 3
                continue
            if src.startswith(('<!', '<?'), pos):
                end = src.find('>', pos) + 1 or n
                out.append(src[pos:end])
                pos = end
                continue
            m = TAG.match(src, pos) if src[pos] == '<' else None
            if m:
                pos = m.end()
                if m.group(1):
                    self.end_tag(m.group(2).lower())
                    out.append(m.group(0))
                    continue
                name, tag, element = self.start_tag(m)
                out.append(tag)
                if name in RAW or name in RCDATA:
                    close = re.compile(r'</%s\s*>' % name, re.I).search(src, pos)
                    if not close:
                        self.error('<%s> が閉じていない' % name)
                        break
                    content = src[pos:close.start()]
                    if name in RCDATA:
                        content = self.text(content, element)
                        if element is not None:
                            self.check_done([element])
                    elif name == 'script' and 'lang-redirect' in content:
                        self.lang_script = content
                    out.append(content + close.group(0))
                    pos = close.end()
                elif element is not None:
                    self.stack.append(element)
                continue
            end = src.find('<', pos + 1)
            end = n if end < 0 else end
            out.append(self.text(src[pos:end]))
            pos = end
        self.check_done(self.stack)

        want = {'ja': page_url(self.page), 'en': page_url(self.page, en=True), 'x-default': page_url(self.page, en=True)}
        if self.alternates != want:
            self.error('<head> の <link rel="alternate" hreflang> がちがう。要るのは: %s'
                       % ', '.join('hreflang="%s" href="%s"' % kv for kv in want.items()))
        if not self.lang_script:
            self.error('<head> に、選んだ言語のページへ移るスクリプト（lang-redirect）がない')
        if not self.title:
            self.error('<title> に英語（data-en）がない')
        if not self.desc:
            self.error('<meta name="description"> がない')
        return ''.join(out)


def ja_pages():
    pages = []
    for folder in FOLDERS:
        for name in sorted(os.listdir(os.path.join(ROOT, folder))):
            if name.endswith('.html'):
                pages.append(posixpath.join(folder, name) if folder else name)
    return pages


def write(page, text):
    """英語のページを書く。中身が前と同じなら書かない。戻り値は「中身が変わったか」"""
    path = os.path.join(ROOT, EN, *page.split('/'))
    if os.path.exists(path):
        with open(path, encoding='utf-8', newline='') as f:
            if f.read() == text:
                return False
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(text)
    print('wrote %s/%-26s %6.1f KB' % (EN, page, len(text.encode('utf-8')) / 1024))
    return True


def update_sitemap(changed):
    """sitemap.xml の英語のページの分を書きかえる。日本語のページの分（の後ろ）に、同じ順で並べる。
    lastmod（更新日）は、中身が変わった英語のページだけ今日にする"""
    with open(SITEMAP, encoding='utf-8', newline='') as f:
        text = f.read()
    nl = '\r\n' if '\r\n' in text else '\n'
    blocks = re.findall(r'  <url>%s.*?%s  </url>%s' % (nl, nl, nl), text, re.S)
    start = text.index(blocks[0])
    end = text.index(blocks[-1]) + len(blocks[-1])
    if text[start:end] != ''.join(blocks) or text[end:].strip() != '</urlset>':
        raise SystemExit('sitemap.xml の形がいつもと違うので、書きかえませんでした（手で確かめる）')
    en_url = SITE_URL + EN + '/'
    ja_blocks, old_dates = [], {}
    for block in blocks:
        loc = re.search(r'<loc>(.*?)</loc>', block).group(1)
        if loc.startswith(en_url):
            m = re.search(r'<lastmod>(.*?)</lastmod>', block)
            old_dates[loc] = m.group(1) if m else ''
        else:
            ja_blocks.append(block)
    today = datetime.date.today().isoformat()
    new = []
    for block in ja_blocks:
        page = url_page(re.search(r'<loc>(.*?)</loc>', block).group(1))
        if not os.path.isfile(os.path.join(ROOT, EN, *page.split('/'))):
            raise SystemExit('sitemap.xml の %s の英語のページがない' % page)
        loc = page_url(page, en=True)
        date = old_dates.get(loc) if old_dates.get(loc) and page not in changed else today
        lines = ['  <url>', '    <loc>%s</loc>' % loc, '    <lastmod>%s</lastmod>' % date]
        lines += re.findall(r'    <image:image>.*?</image:image>', block)
        lines.append('  </url>')
        new.append(nl.join(lines) + nl)
    out = text[:start] + ''.join(ja_blocks) + ''.join(new) + text[end:]
    if out == text:
        print('same  sitemap.xml')
        return
    with open(SITEMAP, 'w', encoding='utf-8', newline='') as f:
        f.write(out)
    print('wrote sitemap.xml（英語のページの分 %dページ）' % len(new))


def main():
    pages = ja_pages()
    built, errors, warnings, scripts = {}, [], [], set()
    for page in pages:
        with open(os.path.join(ROOT, *page.split('/')), encoding='utf-8', newline='') as f:
            src = f.read()
        p = Page(page, set(pages))
        built[page] = p.build(src)
        errors += p.errors
        warnings += p.warnings
        scripts.add(p.lang_script)
    if len(scripts - {None}) > 1:
        errors.append('選んだ言語のページへ移るスクリプト（<head>）が、ページによってちがう（全ページ同じにする）')
    if errors:
        print('\n'.join('× ' + e for e in errors))
        raise SystemExit('上の問題を直すまで、英語のページは作りません（%d 件）' % len(errors))

    changed = {page for page in pages if write(page, built[page])}
    print('英語のページ %d ページ（変わったのは %d ページ）' % (len(pages), len(changed)))
    update_sitemap(changed)

    made = {posixpath.join(EN, page) for page in pages}
    for folder, _dirs, files in os.walk(os.path.join(ROOT, EN)):
        for name in files:
            rel = posixpath.join(os.path.relpath(folder, ROOT).replace(os.sep, '/'), name)
            if rel not in made:
                warnings.append('%s: 日本語のページがない（いらなくなったなら消す）' % rel)
    for w in warnings:
        print('※ ' + w)


if __name__ == '__main__':
    main()

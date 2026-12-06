/* =========================================================
   スキー場絶景集  i18n.js（日本語 ⇄ 英語の切りかえ。jQuery を使わずに動く）
   ・日本語のページと英語のページは別々のページ。英語のページは en/ フォルダの中にあり、
     tools/build_en.py が日本語のページの data-en などから作る（英語のページは直接直さない）
       例: madarao.html ⇄ en/madarao.html、natural-zekkei/kansai.html ⇄ en/natural-zekkei/kansai.html
     別々の URL なので、英語で検索した人の検索結果に英語のページが出る
   ・どのページも右上に「JP / EN」ボタンを出す（ボタンはこのファイルが作る）。
     押すと、選んだ言語をブラウザに覚えさせて（localStorage）、もう一方の言語のページへ移る。
     移り先は、各ページの <head> の <link rel="alternate" hreflang="ja / en"> から読む
   ・前に選んだ言語とちがうページを開いたとき（英語を選んだ人が、Google から日本語のページに来たときなど）は、
     各ページの <head> の小さなスクリプトが、選んだ言語のページへすぐに移す
     （移るあいだは CSS の html.lang-redirect でページを隠す）
   ・何も選んでいない人（Google の検索ロボットも）は、開いたページの言語のまま
   ・英語の書き方（日本語のページの HTML の印。tools/build_en.py が読む）
       data-en="英語"              その要素の文字を英語にする（中の <span> などはそのまま残る）
       data-en-alt="英語"          写真の説明（alt）
       data-en-aria-label="英語"   読み上げソフト用の名前（aria-label）
       data-en-value="…"           フォームの隠し欄の値（お問い合わせメールの件名）
       data-en-content="英語"      <meta> の中身（Google の検索結果に出る説明文）
     ※ 日本語の文を書きかえたら、となりの data-en も一緒に直して、python -I tools/build_en.py を実行する
   ・営業情報の表やグラフなど script.js が作る文字は、script.js の中に日本語と英語の両方があり、
     I18N.lang()（このページの言語）を見て選ぶ
========================================================= */
var I18N = (function () {
    var STORAGE_KEY = 'zekkei-lang';  // ブラウザに覚えさせるときの名前（各ページの <head> のスクリプトと同じ）
    var root = document.documentElement;
    var current = root.getAttribute('lang') === 'en' ? 'en' : 'ja';  // このページの言語

    // 覚えている言語（何も選んでいなければ null）
    function savedLang() {
        try {
            var lang = localStorage.getItem(STORAGE_KEY);
            return lang === 'en' || lang === 'ja' ? lang : null;
        } catch (e) {
            return null;  // 設定で保存が禁止されているブラウザなど
        }
    }

    function saveLang(lang) {
        try {
            localStorage.setItem(STORAGE_KEY, lang);
        } catch (e) {
            // 保存できなくても、ページの移動はできる
        }
    }

    // その言語のページのパス（例: /en/madarao.html）。<head> の <link rel="alternate" hreflang> から
    function pathOf(lang) {
        var link = document.querySelector('link[rel="alternate"][hreflang="' + lang + '"]');
        return link ? new URL(link.href).pathname : null;
    }

    // その言語のページの URL。いま開いているサイトの中で移る（PC で試しているときは localhost のまま）
    function urlOf(lang) {
        var path = pathOf(lang);
        if (!path) return null;
        if (location.protocol === 'file:') {
            // PC の中のファイルとして開いたとき：このページのパスの終わり（/en/madarao.html など）を取りかえる
            var self = pathOf(current);
            if (!self) return null;
            if (/\/$/.test(self)) self += 'index.html';
            if (/\/$/.test(path)) path += 'index.html';
            var here = location.pathname;
            if (here.slice(-self.length) !== self) return null;
            return location.protocol + '//' + location.host + here.slice(0, -self.length) + path + location.hash;
        }
        return path + location.search + location.hash;
    }

    // その言語のページへ移る。replace にするのは、ブラウザの「戻る」でもう一方の言語のページに戻らないように
    // （地図のタブから開いたタブで、「日本地図にもどる」がそのタブを閉じられるようにするためでもある）
    function go(lang) {
        if (lang === current) return;
        var url = urlOf(lang);
        if (url) location.replace(url);
    }

    // 右上の「JP / EN」ボタン（見た目は CSS の .lang-switch）
    function buildSwitch() {
        var box = document.createElement('div');
        box.className = 'lang-switch';
        box.setAttribute('role', 'group');
        box.setAttribute('aria-label', 'Language / 言語');
        [['ja', 'JP', '日本語で表示'], ['en', 'EN', 'Show in English']].forEach(function (item) {
            var button = document.createElement('button');
            button.type = 'button';
            button.textContent = item[1];
            button.title = item[2];
            button.setAttribute('data-lang', item[0]);
            button.setAttribute('aria-pressed', String(item[0] === current));
            button.addEventListener('click', function () {
                saveLang(item[0]);
                go(item[0]);
            });
            box.appendChild(button);
        });
        // ページのいちばん最初に置く（キーボードの Tab でも最初に選べるように）
        document.body.insertBefore(box, document.body.firstChild);
    }

    buildSwitch();

    // 別のタブで言語を切りかえたら、このタブも合わせる（日本地図のタブと、スキー場のタブなど）
    window.addEventListener('storage', function (e) {
        if (e.key === STORAGE_KEY && savedLang()) {
            go(savedLang());
        }
    });

    // ブラウザの「戻る」で、前の表示のままのページが出てきたときも、いま選んでいる言語に合わせる
    window.addEventListener('pageshow', function (e) {
        if (e.persisted && savedLang()) {
            go(savedLang());
        }
    });

    return {
        // このページの言語（'ja' か 'en'）
        lang: function () {
            return current;
        },
        // 前のしくみ（ページの中で言語を切りかえていたころ）の名残り。いまは言語を変えるとページごと移るので、呼ばれない
        onChange: function () {}
    };
})();

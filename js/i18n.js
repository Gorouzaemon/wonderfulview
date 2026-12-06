/* =========================================================
   スキー場絶景集  i18n.js（日本語 ⇄ 英語の切りかえ。jQuery を使わずに動く）
   ・どのページも右上に「JP / EN」ボタンを出す（ボタンはこのファイルが作る）
   ・EN を押すと、HTML に data-en="…" と書いてある文字を英語にする。JP を押すと日本語に戻す
   ・選んだ言語はブラウザに覚えさせる（localStorage）。ほかのページに移っても、
     別のタブで開いても、次に来たときも、同じ言語で表示される
   ・英語の書き方（HTML の印）
       data-en="英語"              その要素の文字を英語にする（中の <span> などはそのまま残る）
       data-en-alt="英語"          写真の説明（alt）
       data-en-aria-label="英語"   読み上げソフト用の名前（aria-label）
       data-en-value="…"           フォームの隠し欄の値（お問い合わせメールの件名）
     ※ 日本語の文を書きかえたら、となりの data-en も一緒に直すこと
   ・営業情報の表やグラフなど script.js が作る文字は、script.js の中に日本語と英語の両方があり、
     言語が切りかわると script.js が作り直す（I18N.onChange で知らせる）
   ・ページを開いた最初の一瞬：各ページの <head> の小さなスクリプトが、英語を選んでいる人のときだけ
     <html> に class="lang-en" を付け、ここで英語にし終わるまでページを隠しておく（CSS）。
     日本語が一瞬見えてから英語に変わる、ということが起きないように
   ・何も選んでいない人（Google の検索ロボットも）は日本語のまま。英語にするのは EN を押した人だけ
========================================================= */
var I18N = (function () {
    var STORAGE_KEY = 'zekkei-lang';  // ブラウザに覚えさせるときの名前（各ページの <head> のスクリプトと同じ）
    var ATTRS = ['alt', 'aria-label', 'value'];  // data-en-◯◯ で英語にできる属性
    var root = document.documentElement;
    var current = 'ja';
    var listeners = [];

    // 覚えている言語（何も選んでいなければ日本語）
    function savedLang() {
        try {
            return localStorage.getItem(STORAGE_KEY) === 'en' ? 'en' : 'ja';
        } catch (e) {
            return 'ja';  // 設定で保存が禁止されているブラウザなど
        }
    }

    function saveLang(lang) {
        try {
            localStorage.setItem(STORAGE_KEY, lang);
        } catch (e) {
            // 保存できなくても、このページの中での切りかえはできる
        }
    }

    function each(selector, fn) {
        Array.prototype.forEach.call(document.querySelectorAll(selector), fn);
    }

    // data-en：要素のすぐ中にある文字（子要素の外の、空白でない最初の文字）を入れかえる。
    // 元の日本語は覚えておいて、JP に戻すときに使う
    function swapText(el, lang) {
        if (!el.i18nNode) {
            for (var node = el.firstChild; node; node = node.nextSibling) {
                if (node.nodeType === 3 && node.nodeValue.trim()) {
                    el.i18nNode = node;
                    el.i18nJa = node.nodeValue;
                    break;
                }
            }
            if (!el.i18nNode) return;
        }
        el.i18nNode.nodeValue = lang === 'en' ? el.getAttribute('data-en') : el.i18nJa;
    }

    // data-en-alt など：属性を入れかえる（元の日本語は覚えておく）
    function swapAttr(el, attr, lang) {
        var saved = el.i18nAttrs || (el.i18nAttrs = {});
        if (!saved.hasOwnProperty(attr)) {
            saved[attr] = el.getAttribute(attr);
        }
        el.setAttribute(attr, lang === 'en' ? el.getAttribute('data-en-' + attr) : saved[attr]);
    }

    function apply(lang) {
        current = lang;
        each('[data-en]', function (el) {
            swapText(el, lang);
        });
        ATTRS.forEach(function (attr) {
            each('[data-en-' + attr + ']', function (el) {
                swapAttr(el, attr, lang);
            });
        });
        root.setAttribute('lang', lang);
        root.classList.toggle('lang-en', lang === 'en');
        each('.lang-switch button', function (button) {
            button.setAttribute('aria-pressed', String(button.getAttribute('data-lang') === lang));
        });
    }

    // 言語を切りかえて、script.js に知らせる（表やグラフを作り直してもらう）
    function change(lang) {
        if (lang === current) return;
        apply(lang);
        listeners.forEach(function (fn) {
            try {
                fn(lang);
            } catch (e) {
                // 1つが失敗しても、ほかの作り直しは続ける
                if (window.console) console.error(e);
            }
        });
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
            button.addEventListener('click', function () {
                saveLang(item[0]);
                change(item[0]);
            });
            box.appendChild(button);
        });
        // ページのいちばん最初に置く（キーボードの Tab でも最初に選べるように）
        document.body.insertBefore(box, document.body.firstChild);
    }

    buildSwitch();
    apply(savedLang());
    root.classList.add('i18n-ready');  // ページを見せる（英語のときは、ここまで CSS で隠している）

    // 別のタブで言語を切りかえたら、このタブも合わせる（日本地図のタブと、スキー場のタブなど）
    window.addEventListener('storage', function (e) {
        if (e.key === STORAGE_KEY) {
            change(savedLang());
        }
    });

    // ブラウザの「戻る」で、前の表示のままのページが出てきたときも、いま選んでいる言語に合わせる
    window.addEventListener('pageshow', function (e) {
        if (e.persisted) {
            change(savedLang());
        }
    });

    return {
        // いまの言語（'ja' か 'en'）
        lang: function () {
            return current;
        },
        // 言語が切りかわったときに呼んでほしい関数を登録する（script.js が使う）
        onChange: function (fn) {
            listeners.push(fn);
        }
    };
})();

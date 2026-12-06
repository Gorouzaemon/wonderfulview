/* =========================================================
   自然の絶景集  natural.js（jQuery を使わずに動く）
   1. 緯度・経度 → 地図の上の位置（スキー場の日本地図と同じ計算）
   2. 下に出るお知らせ（トースト）
   3. 日本地図のエリア（カーソルで金色＋名前、クリックでエリアのページへ）
   4. エリアの地図（県はカーソルで金色、クリックでその県の写真のページへ。点は場所の名前を出す）
   5. 写真がまだない県や場所の「準備中」
   ・ページそのものは tools/build_pages.py が作る
   ・パソコン：カーソルを乗せるだけで反応する
   ・スマホ：1回目のタップで金色（名前）、2回目のタップで開く
   ・ページの移動はすべて同じタブ
========================================================= */
(function () {
    'use strict';

    // 英語表示のときは英語の文を使う（JP / EN ボタンは ../js/i18n.js）
    function L(ja, en) {
        return window.I18N && I18N.lang() === 'en' ? en : ja;
    }

    function each(list, fn) {
        Array.prototype.forEach.call(list, fn);
    }


    /* ---------------------------------------------------------
       1. 緯度・経度 → 地図の上の位置
       スキー場の日本地図（js/script.js の MAP_PROJECTION）と同じ式。
       地図の形も同じ式で作ってあるので、点と地図がぴったり合う
    --------------------------------------------------------- */
    var PROJECTION = {
        n: 0.586,
        lon0: 137,
        a: 2847.1848, b: 396.5492, c: 792.2543,
        d: 397.5101, e: -2826.0499, f: -2870.9656
    };

    // 戻り値は「スキー場の日本地図（741 × 582）の左上からの位置」
    function baseXY(lat, lon) {
        var p = PROJECTION;
        var rad = Math.PI / 180;
        var rho = Math.pow(Math.tan(Math.PI / 4 - lat * rad / 2), p.n) / p.n;
        var theta = p.n * (lon - p.lon0) * rad;
        var x = rho * Math.sin(theta);
        var y = -rho * Math.cos(theta);
        return { x: p.a * x + p.b * y + p.c, y: p.d * x + p.e * y + p.f };
    }


    /* ---------------------------------------------------------
       2. 下に出るお知らせ（トースト）
    --------------------------------------------------------- */
    var toastTimer = null;

    function toast(message) {
        var box = document.getElementById('js-toast');
        if (!box) return;
        box.textContent = message;
        box.style.display = 'block';
        clearTimeout(toastTimer);
        toastTimer = setTimeout(function () {
            box.style.display = 'none';
        }, 2600);
    }


    /* ---------------------------------------------------------
       いま使っているのがマウスか、指（タップ）か、キーボードか
    --------------------------------------------------------- */
    var lastInput = 'mouse';

    document.addEventListener('pointerdown', function (e) {
        lastInput = e.pointerType || 'mouse';
    }, true);

    document.addEventListener('keydown', function () {
        lastInput = 'keyboard';
    }, true);

    function isTouch() {
        return lastInput === 'touch' || lastInput === 'pen';
    }


    /* ---------------------------------------------------------
       3. 日本地図のエリア
    --------------------------------------------------------- */
    function setupJapanMap() {
        var map = document.getElementById('js-natural-map');
        if (!map) return;

        var links = map.querySelectorAll('.area-link');
        var labels = map.querySelectorAll('.map-label');
        var active = null;

        function setActive(id) {
            active = id;
            each(links, function (link) {
                link.classList.toggle('is-active', link.getAttribute('data-area') === id);
            });
            each(labels, function (label) {
                label.classList.toggle('is-shown', label.getAttribute('data-area') === id);
            });
        }

        each(links, function (link) {
            var id = link.getAttribute('data-area');

            link.addEventListener('pointerenter', function (e) {
                if (e.pointerType === 'mouse') setActive(id);
            });
            link.addEventListener('pointerleave', function (e) {
                if (e.pointerType === 'mouse' && active === id) setActive(null);
            });
            link.addEventListener('focus', function () {
                setActive(id);
            });
            link.addEventListener('blur', function () {
                if (active === id) setActive(null);
            });

            // スマホ：1回目のタップは金色＋名前だけ。同じエリアをもう一度タップしたら開く
            link.addEventListener('click', function (e) {
                if (isTouch() && active !== id) {
                    e.preventDefault();
                    setActive(id);
                }
            });
        });

        // 地図の外（海など）をタップしたら元に戻す
        document.addEventListener('click', function (e) {
            if (!e.target.closest || !e.target.closest('.area-link')) {
                setActive(null);
            }
        });
    }


    /* ---------------------------------------------------------
       4. エリアの地図
       ・県（.pref-link）：カーソルを乗せると金色。クリックでその県の写真のページへ
       ・点（.spot）：場所の名前を出す。クリックで県のページのその場所へ。点に乗せている間は、その県も金色にする
       ・スマホ：1回目のタップで金色（点は名前）、同じところをもう一度タップしたら開く
       ・点の位置は HTML の data-lat（緯度）・data-lon（経度）から計算する
       ・地図の範囲は、地図（svg）の data-frame（スキー場の日本地図の上での「左 上 幅 高さ」）
    --------------------------------------------------------- */
    function setupAreaMaps() {
        var boxes = document.querySelectorAll('.js-natural-area-map');
        if (!boxes.length) return;

        each(boxes, function (box) {
            var svg = box.querySelector('svg[data-frame]');
            if (!svg) return;
            var frame = svg.getAttribute('data-frame').split(' ').map(Number);

            // 地図の「幅 ÷ 高さ」。縦に長い地図（九州など）も1画面に収まるように CSS が使う
            var size = svg.getAttribute('viewBox').split(' ').map(Number);
            box.style.setProperty('--map-ratio', size[2] / size[3]);

            each(box.querySelectorAll('.spot'), function (spot) {
                var pos = baseXY(Number(spot.getAttribute('data-lat')), Number(spot.getAttribute('data-lon')));
                spot.style.left = (pos.x - frame[0]) / frame[2] * 100 + '%';
                spot.style.top = (pos.y - frame[1]) / frame[3] * 100 + '%';
            });
        });

        var prefLinks = document.querySelectorAll('.js-natural-area-map .pref-link');
        var spots = document.querySelectorAll('.js-natural-area-map .spot');
        var activePref = null;  // 金色にしている県の番号
        var activeSpot = null;  // 名前を出している点

        function setActive(pref, spot) {
            activePref = pref;
            activeSpot = spot;
            each(prefLinks, function (link) {
                link.classList.toggle('is-active', pref !== null && link.getAttribute('data-pref') === pref);
            });
            each(spots, function (s) {
                s.classList.toggle('is-active', s === spot);
            });
        }

        each(prefLinks, function (link) {
            var pref = link.getAttribute('data-pref');

            link.addEventListener('pointerenter', function (e) {
                if (e.pointerType === 'mouse') setActive(pref, null);
            });
            link.addEventListener('pointerleave', function (e) {
                if (e.pointerType === 'mouse' && activePref === pref && !activeSpot) setActive(null, null);
            });
            link.addEventListener('focus', function () {
                setActive(pref, null);
            });
            link.addEventListener('blur', function () {
                if (activePref === pref && !activeSpot) setActive(null, null);
            });
            // スマホ：1回目のタップは金色だけ。同じ県をもう一度タップしたら開く
            link.addEventListener('click', function (e) {
                if (isTouch() && (activePref !== pref || activeSpot)) {
                    e.preventDefault();
                    setActive(pref, null);
                }
            });
        });

        each(spots, function (spot) {
            var pref = spot.getAttribute('data-pref');

            spot.addEventListener('pointerenter', function (e) {
                if (e.pointerType === 'mouse') setActive(pref, spot);
            });
            spot.addEventListener('pointerleave', function (e) {
                if (e.pointerType === 'mouse' && activeSpot === spot) setActive(null, null);
            });
            // スマホ：1回目のタップは名前だけ。同じ点をもう一度タップしたら開く
            spot.addEventListener('click', function (e) {
                if (isTouch() && activeSpot !== spot) {
                    e.preventDefault();
                    setActive(pref, spot);
                }
            });
        });

        // 地図の外（海など）をタップしたら元に戻す
        document.addEventListener('click', function (e) {
            if (!e.target.closest || !e.target.closest('.pref-link, .spot')) {
                setActive(null, null);
            }
        });
    }


    /* ---------------------------------------------------------
       5. 写真がまだない県や場所（data-soon が付いた県や点）は「準備中」と出す
       ・お知らせの文は data-soon-ja / data-soon-en（県のとき。tools/build_pages.py が入れる）。ないときは場所の文
    --------------------------------------------------------- */
    function setupComingSoon() {
        each(document.querySelectorAll('[data-soon]'), function (link) {
            link.addEventListener('click', function (e) {
                if (e.defaultPrevented) return;  // スマホの1回目のタップ（金色にした・名前を出しただけ）のとき
                e.preventDefault();
                toast(L(link.getAttribute('data-soon-ja') || 'この場所の写真は、これから載せます。',
                        link.getAttribute('data-soon-en') || 'Photos from this place are coming soon.'));
            });
        });
    }

    setupJapanMap();
    setupAreaMaps();
    setupComingSoon();  // 県や点の動き（setupAreaMaps）より後に置く
})();

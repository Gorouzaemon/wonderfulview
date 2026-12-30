/* =========================================================
   スキー場絶景集  script.js（jQuery）
   1. 日本地図のスポット（トップページ）
   2. 「日本地図へ」のスクロール・地図や写真がふわっと出てくる動き
   3. 右側のタブ（トップページ）
   4. 写真の拡大表示＝ライトボックス（スキー場ページ）
   5. 「日本地図にもどる」ボタン（スキー場ページ）
   6. 訪問数（トップページのプロフィール写真をクリック）
   7. 本日のスキー場営業情報（トップページの日本地図の下の表）
   8. 今シーズンの積雪グラフ（営業情報の表の下）
   9. お問い合わせ（トップページのいちばん下）
   10. スキー場ニュース（トップページのタイトルの下）
   ※ 日本語と英語の切りかえ（右上の JP / EN）は js/i18n.js。
     ここで作る文字は L('日本語', 'English') のように両方書く（下の「0.」）
========================================================= */

if (window.jQuery) {
    $(function () {
        setupMapSpots();
        setupScrollCue();
        setupReveal();
        setupSideTab();
        setupGallery();
        setupBackLink();
        setupVisitCounter();
        setupSnowTable();
        setupSnowChart();
        setupContactForm();
        setupNews();
        // JP / EN を切りかえたら、営業情報の表と積雪グラフを、選んだ言語で作り直す
        onLanguageChange(function () {
            setupSnowTable();
            setupSnowChart();
        });
    });
} else {
    // jQuery が読み込めなかったとき（ネットにつながっていないときなど）は、
    // CSS で隠している地図や写真をそのまま表示する
    document.documentElement.className += ' no-jquery';
}


/* ---------------------------------------------------------
   0. 日本語 ⇄ 英語（右上の JP / EN ボタン。しくみは js/i18n.js）
   ・英語のページ（en/ の中）は、tools/build_en.py が日本語のページの data-en="英語" などから作る
   ・ここ（script.js）で作る文字は L('日本語', 'English') と両方書いておくと、そのページの言語の方が使われる
   ・onLanguageChange(関数) は前のしくみ（ページの中で切りかえていたころ）の名残り。
     いまは言語を変えるとページごと移るので、登録しても呼ばれない（消さなくても困らない）
   ・data/snow.js（毎日自動で書き換わる）のスキー場名・県・天気は日本語なので、英語をここに用意しておく。
     スキー場を増やしたら RESORT_NAMES_EN にも英語の名前を足す（足さないと英語表示でも日本語のまま出る）
--------------------------------------------------------- */
function isEnglish() {
    return Boolean(window.I18N && I18N.lang() === 'en');
}

function L(ja, en) {
    return isEnglish() ? en : ja;
}

function onLanguageChange(fn) {
    if (window.I18N) {
        I18N.onChange(fn);
    }
}

// スキー場の英語名（左は data/snow.js の id）
var RESORT_NAMES_EN = {
    zao: 'Zao Onsen',
    madarao: 'Madarao Kogen',
    shiga: 'Shiga Kogen',
    happo: 'Hakuba Happo-One',
    iwatake: 'Hakuba Iwatake',
    goryu: 'Hakuba47 & Goryu',
    tsugaike: 'Tsugaike Kogen',
    cortina: 'Hakuba Cortina',
    biwako: 'Biwako Valley',
    okuibuki: 'Okuibuki'
};

var PREFS_EN = {
    '山形県': 'Yamagata Prefecture',
    '長野県': 'Nagano Prefecture',
    '滋賀県': 'Shiga Prefecture'
};

// 天気の言葉（tools/update_snow.py の WEATHER_CODES と同じ言葉）
var WEATHER_EN = {
    '快晴': 'Clear',
    '晴れ': 'Sunny',
    '晴れ時々くもり': 'Partly cloudy',
    'くもり': 'Cloudy',
    '霧': 'Fog',
    '霧雨': 'Drizzle',
    '着氷性の霧雨': 'Freezing drizzle',
    '小雨': 'Light rain',
    '雨': 'Rain',
    '強い雨': 'Heavy rain',
    '着氷性の雨': 'Freezing rain',
    '小雪': 'Light snow',
    '雪': 'Snow',
    '大雪': 'Heavy snow',
    '霧雪': 'Snow grains',
    'にわか雨': 'Showers',
    '激しいにわか雨': 'Heavy showers',
    'にわか雪': 'Snow showers',
    '強いにわか雪': 'Heavy snow showers',
    '雷雨': 'Thunderstorm',
    '雷雨・ひょう': 'Thunderstorm, hail',
    '激しい雷雨': 'Severe thunderstorm'
};

// 上にない言葉が来たときは、アイコンの名前から英語にする
var WEATHER_ICON_EN = {
    'sun': 'Sunny',
    'cloud-sun': 'Partly cloudy',
    'cloud': 'Cloudy',
    'rain': 'Rain',
    'drizzle': 'Drizzle',
    'fog': 'Fog',
    'thunder': 'Thunderstorm',
    'snow': 'Snow'
};

var MONTHS_EN = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

function resortName(resort) {
    return (isEnglish() && RESORT_NAMES_EN[resort.id]) || resort.name;
}

function prefName(pref) {
    return (isEnglish() && PREFS_EN[pref]) || pref;
}

function weatherLabel(weather) {
    if (!isEnglish()) return weather.label;
    return WEATHER_EN[weather.label] || WEATHER_ICON_EN[weather.icon] || weather.label;
}

// 英語表示の日時：「2026-12-05T22:09:39+09:00」→「Dec 5, 22:09」（日本時間のまま）
function timeLabelEn(iso) {
    var time = new Date(iso).getTime();
    if (isNaN(time)) return '';
    var japan = new Date(time + 9 * 60 * 60 * 1000);
    var minutes = japan.getUTCMinutes();
    return MONTHS_EN[japan.getUTCMonth()] + ' ' + japan.getUTCDate() + ', ' +
        japan.getUTCHours() + ':' + (minutes < 10 ? '0' : '') + minutes;
}

// 「0〜25cm」の「〜」は、英語表示では「–」（0–25cm）
function rangeMark() {
    return L('〜', '–');
}


/* ---------------------------------------------------------
   1. 地図のスポット（日本地図と、白馬村＆小谷村の地図）
   ・HTML の data-lat（緯度）/ data-lon（経度）から、地図のどこに点を置くか計算する
   ・パソコン：カーソルを乗せるだけで青 → 赤になり、スキー場名が出る（見た目は CSS の .is-active）
   ・スマホ：1回目のタップで名前を出し、2回目で開く
   ・日本地図の点は HTML の target="_blank" で別のタブで開く
--------------------------------------------------------- */

// 地図画像（日本地図 緑.png）がどんな図法で描かれているかを計算で割り出した値。
// 基本的に触らなくてOK。スキー場を増やすときは HTML に緯度・経度を書くだけ。
var MAP_PROJECTION = {
    width: 741,    // 元の地図画像の幅（px）
    height: 582,   // 元の地図画像の高さ（px）
    n: 0.586,      // 円錐図法の係数
    lon0: 137,     // 基準の経度
    a: 2847.1848, b: 396.5492, c: 792.2543,     // 横位置の係数
    d: 397.5101, e: -2826.0499, f: -2870.9656   // 縦位置の係数
};

// 緯度・経度 → 地図画像の左上からの位置（％）
function latLonToPercent(lat, lon) {
    var p = MAP_PROJECTION;
    var rad = Math.PI / 180;
    var rho = Math.pow(Math.tan(Math.PI / 4 - lat * rad / 2), p.n) / p.n;
    var theta = p.n * (lon - p.lon0) * rad;
    var x = rho * Math.sin(theta);
    var y = -rho * Math.cos(theta);

    return {
        left: (p.a * x + p.b * y + p.c) / p.width * 100,
        top: (p.d * x + p.e * y + p.f) / p.height * 100
    };
}

function setupMapSpots() {
    var $spots = $('.spot');
    if (!$spots.length) return;

    // 日本地図：緯度・経度から点の位置を決める
    $('#js-map .spot').each(function () {
        var pos = latLonToPercent($(this).data('lat'), $(this).data('lon'));
        $(this).css({ left: pos.left + '%', top: pos.top + '%' });
    });

    // 白馬村＆小谷村の地図：地図の上下左右の端の緯度・経度（data-north など）から比例で位置を決める
    $('.js-area-map').each(function () {
        var $map = $(this);
        var north = $map.data('north');
        var south = $map.data('south');
        var west = $map.data('west');
        var east = $map.data('east');

        $map.find('.spot').each(function () {
            var left = ($(this).data('lon') - west) / (east - west) * 100;
            var top = (north - $(this).data('lat')) / (north - south) * 100;
            $(this).css({ left: left + '%', top: top + '%' });
        });
    });

    // パソコン（マウス）：カーソルを乗せただけで赤＋名前、外したら元に戻す
    // （pointerType で「マウスか指か」を見分けるので、タッチ対応のノートPCでもマウスならこちらになる）
    $spots.on('pointerenter', function (e) {
        if (e.originalEvent.pointerType === 'mouse') {
            $(this).addClass('is-active');
        }
    }).on('pointerleave', function (e) {
        if (e.originalEvent.pointerType === 'mouse') {
            $(this).removeClass('is-active');
        }
    });

    // スマホ（指でタップ）：1回目のタップは名前を出すだけ、もう一度タップで開く
    var inputType = 'mouse';
    $spots.on('pointerdown', function (e) {
        inputType = e.originalEvent.pointerType;
    }).on('click', function (e) {
        if (inputType !== 'mouse' && !$(this).hasClass('is-active')) {
            e.preventDefault();
            $spots.removeClass('is-active');
            $(this).addClass('is-active');
        }
    });

    // スマホで点以外の場所をタップしたら名前を消す
    $(document).on('pointerdown', function (e) {
        if (e.originalEvent.pointerType !== 'mouse' && !$(e.target).closest('.spot').length) {
            $spots.removeClass('is-active');
        }
    });
}


/* ---------------------------------------------------------
   2. 「日本地図へ」を押したら地図までなめらかにスクロール
      スクロールして見えてきたものを、下からふわっと出す
      （class="reveal" が付いているもの＋スキー場ページの写真1枚1枚）
--------------------------------------------------------- */
function setupScrollCue() {
    $('#js-scroll-cue').on('click', function (e) {
        e.preventDefault();
        var target = $($(this).attr('href')).offset().top;
        $('html, body').animate({ scrollTop: target }, 700);
    });
}

function setupReveal() {
    // 最初は CSS で隠れているもの（地図と、スキー場ページの写真1枚1枚）
    var $targets = $('.reveal, #js-gallery li');
    if (!$targets.length) return;

    function check() {
        // 画面の下から15%くらいのところまで来たら表示する
        var scrollTop = $(window).scrollTop();
        var winHeight = $(window).height();
        var line = scrollTop + winHeight * 0.85;
        // ページのいちばん下まで来たら、残りも全部出す（最後の写真が出ないままにならないように）
        if (scrollTop + winHeight >= $(document).height() - 5) {
            line = Infinity;
        }
        var count = 0;  // 同時に出るものは少しずつ時間差をつける
        $targets.not('.is-visible').each(function () {
            if ($(this).offset().top < line) {
                $(this).css('transition-delay', Math.min(count, 6) * 0.08 + 's').addClass('is-visible');
                count++;
            }
        });
    }

    $(window).on('scroll resize', check);
    check();
}


/* ---------------------------------------------------------
   3. 右側のタブ
   ・リンク先がまだ無い（href="#"）間は「準備中」のお知らせを出す
   ・サイトができたら index.html の href を書きかえるだけで普通のリンクになる
--------------------------------------------------------- */
function setupSideTab() {
    var $toast = $('#js-toast');

    $('#js-side-tab').on('click', function (e) {
        if ($(this).attr('href') === '#') {
            e.preventDefault();
            $toast.html(L('スキー場以外の絶景集は準備中です。<br>お楽しみに！',
                'Vistas beyond ski resorts are coming soon.<br>Stay tuned!'))
                .stop(true, true)
                .fadeIn(200)
                .delay(2200)
                .fadeOut(400);
        }
    });
}


/* ---------------------------------------------------------
   4. 写真の拡大表示（ライトボックス）
   ・写真をクリック → 大きく表示
   ・‹ › ボタン／キーボードの ← → ／スマホは左右スワイプで前後の写真へ
   ・× ボタン／暗いところをクリック／Esc キーで閉じる
--------------------------------------------------------- */
function setupGallery() {
    var $links = $('#js-gallery .gallery-link');
    if (!$links.length) return;

    var $lightbox = $('#js-lightbox');
    var $image = $lightbox.find('.lightbox-image');
    var $count = $lightbox.find('.lightbox-count');
    var current = 0;      // いま表示している写真の番号（0から数える）
    var $lastFocus = $(); // 閉じたときにフォーカスを戻す場所

    // 見出しに写真の枚数を表示（写真を増やすと自動で変わる。英語表示では「9 photos」）
    function showPhotoCount() {
        $('#js-photo-count').text(L('全' + $links.length + '枚', $links.length + ' photos'));
    }
    showPhotoCount();
    onLanguageChange(showPhotoCount);

    // 大きい写真の読み込みが終わったら、ふわっと表示
    $image.on('load', function () {
        $(this).stop(true).animate({ opacity: 1 }, 250);
    });

    function show(index) {
        current = (index + $links.length) % $links.length; // 最後の次は最初に戻る
        var $link = $links.eq(current);
        var src = $link.attr('href');

        $count.text((current + 1) + ' / ' + $links.length);
        // 写真の説明は毎回入れなおす（JP / EN を切りかえたあと、同じ写真を開いたときのため）
        $image.attr('alt', $link.find('img').attr('alt'));

        if ($image.attr('src') === src) {
            $image.stop(true).css('opacity', 1);
            return;
        }
        $image.stop(true).css('opacity', 0).attr('src', src);

        // 前後の写真を先に読み込んでおく（切りかえが速くなる）
        $.each([current - 1, current + 1], function (i, n) {
            new Image().src = $links.eq((n + $links.length) % $links.length).attr('href');
        });
    }

    function open(index) {
        $lastFocus = $(document.activeElement);
        show(index);
        $lightbox.addClass('is-open');
        $('body').addClass('is-locked');
        $lightbox.find('.lightbox-close').trigger('focus');
    }

    function close() {
        $lightbox.removeClass('is-open');
        $('body').removeClass('is-locked');
        $lastFocus.trigger('focus');
    }

    $links.on('click', function (e) {
        e.preventDefault();
        open($links.index(this));
    });

    // 絶景ポイントの「写真を見る」：ギャラリーの中の同じ写真（href が同じもの）を大きく表示する
    // （写真の並びを変えても、href が同じならその写真が開く）
    $('.point-photo').on('click', function (e) {
        var index = $links.index($links.filter('[href="' + $(this).attr('href') + '"]'));
        if (index < 0) return;  // ギャラリーにない写真なら、ふつうのリンクとして開く
        e.preventDefault();
        open(index);
    });

    $lightbox.find('.lightbox-prev').on('click', function () {
        show(current - 1);
    });
    $lightbox.find('.lightbox-next').on('click', function () {
        show(current + 1);
    });
    $lightbox.find('.lightbox-close').on('click', close);

    // 写真の外側（暗いところ）をクリックしたら閉じる
    $lightbox.on('click', function (e) {
        if (e.target === this) close();
    });

    // キーボード：← → で切りかえ、Esc で閉じる
    $(document).on('keydown', function (e) {
        if (!$lightbox.hasClass('is-open')) return;
        if (e.key === 'ArrowLeft') show(current - 1);
        if (e.key === 'ArrowRight') show(current + 1);
        if (e.key === 'Escape') close();
    });

    // スマホ：左右にスワイプで切りかえ
    var touchStartX = null;
    $lightbox.on('touchstart', function (e) {
        touchStartX = e.originalEvent.touches[0].clientX;
    }).on('touchend', function (e) {
        if (touchStartX === null) return;
        var diff = e.originalEvent.changedTouches[0].clientX - touchStartX;
        if (Math.abs(diff) > 50) {
            show(diff < 0 ? current + 1 : current - 1);
        }
        touchStartX = null;
    });
}


/* ---------------------------------------------------------
   5. 「日本地図にもどる」ボタン
   ・地図から別のタブで開いたときは、このタブを閉じて元の地図のタブに戻る
   ・このページを直接開いたとき（元の地図のタブがないとき）は、ふつうに地図のページへ移動する
   ・「白馬村＆小谷村にもどる」などの日本地図以外へのボタンは、ふつうのリンクのまま
--------------------------------------------------------- */
function setupBackLink() {
    $('.back-link[href="index.html"]').on('click', function (e) {
        var mapTab = window.opener;  // このタブを開いた元のタブ（地図のページ）
        if (!mapTab || mapTab.closed) return;  // 元のタブがない → ふつうのリンクとして地図へ

        e.preventDefault();
        var href = $(this).attr('href');
        mapTab.focus();
        window.close();

        // ブラウザの都合でタブを閉じられなかったときは、ふつうに地図のページへ移動
        setTimeout(function () {
            location.href = href;
        }, 300);
    });
}


/* ---------------------------------------------------------
   6. 訪問数（アクセスカウンター）
   ・トップページのプロフィール写真をクリックすると、下に訪問数がちょろっと出る
   ・もう一度クリックすると隠れる
   ・数字は GoatCounter（アクセス数を数えるサービス）から取ってくる
     GoatCounter 側で最大4時間ほど前の数字が表示されるので、すぐには増えないことがある
--------------------------------------------------------- */
var GOATCOUNTER_TOTAL_URL = 'https://gorouzaemon.goatcounter.com/counter/TOTAL.json';

function setupVisitCounter() {
    var $counter = $('#js-visit-counter');
    if (!$counter.length) return;
    // いま出している内容（JP / EN を切りかえたら、同じ内容を選んだ言語で出し直す）
    // 'loading'（読み込み中）、'failed'（読み込めなかった）、または訪問数（「1,234」のような3桁区切りの文字列）
    var state = null;

    function show() {
        if (state === 'loading') {
            $counter.text(L('訪問数を読み込み中…', 'Loading the visit count…'));
        } else if (state === 'failed') {
            $counter.text(L('訪問数を読み込めませんでした', 'Couldn\'t load the visit count'));
        } else if (state !== null) {
            $counter.text(L('これまでの訪問数：', 'Total visits: ') + state);
        }
    }

    $('#js-profile-photo').on('click', function () {
        // 出ているときはしまう
        if ($counter.is(':visible')) {
            $counter.stop(true, true).slideUp(200);
            return;
        }

        state = 'loading';
        show();
        $counter.stop(true, true).slideDown(200);

        $.getJSON(GOATCOUNTER_TOTAL_URL)
            .done(function (data) {
                state = String(data.count);
                show();
            })
            .fail(function () {
                state = 'failed';
                show();
            });
    });

    onLanguageChange(show);
}


/* ---------------------------------------------------------
   7. 本日のスキー場営業情報（トップページの日本地図の下の表）
   ・data/snow.js の中身（window.SNOW_DATA）を表にする
     data/snow.js は GitHub 上のプログラム（tools/update_snow.py）が毎日書き換える
   ・滑走可否の色は CSS の .snow-status（全面可＝水色、大部分可＝黄緑、一部可＝黄色、クローズ＝灰色）
   ・コースの欄は「滑走できるコース数/全コース数」。読めなかったスキー場は「—」
   ・読み取れなかったスキー場や、更新が止まった古いデータは、
     間違った情報を出さないように「公式サイトを確認」にする
--------------------------------------------------------- */
var SNOW_STATUS = {
    full: { label: '全面可', en: 'Fully open', className: 'is-full' },
    mostly: { label: '大部分可', en: 'Mostly open', className: 'is-mostly' },
    partial: { label: '一部可', en: 'Partly open', className: 'is-partial' },
    closed: { label: 'クローズ', en: 'Closed', className: 'is-closed' },
    unknown: { label: '公式サイトを確認', en: 'See official site', className: 'is-unknown' }
};
var SNOW_MAX_AGE_DAYS = 3;  // これより古いデータは表示しない

function setupSnowTable() {
    var $rows = $('#js-snow-rows');
    var data = window.SNOW_DATA;
    if (!$rows.length || !data) return;  // 読み込めなければ HTML に書いてあるお知らせのまま

    var ageDays = (Date.now() - new Date(data.updatedAt).getTime()) / (24 * 60 * 60 * 1000);
    var isOld = !(ageDays <= SNOW_MAX_AGE_DAYS);

    // 作り直すとき（JP / EN の切りかえ）のために、前に作った行を消しておく
    $rows.siblings('tbody').remove();
    $rows.empty();

    // 同じ県のスキー場をまとめる（県の順番は、表に初めて出てくる順）。
    // 県ごとに <tbody> を分けて、いちばん上の行に県の名前を明朝体で出す（見た目は CSS の .snow-pref）
    var groups = [];
    $.each(data.resorts, function (i, resort) {
        var pref = resort.pref || '';  // 県が書かれていない古いデータなら、見出しなしで並べる
        var group = $.grep(groups, function (g) {
            return g.pref === pref;
        })[0];
        if (!group) {
            group = { pref: pref, resorts: [] };
            groups.push(group);
        }
        group.resorts.push(resort);
    });

    var columns = $('#js-snow-table thead th').length;  // 県の名前の行は、表の横幅いっぱいに広げる
    var $body = $rows;  // 1つ目の県は HTML にある tbody に入れ、2つ目からは新しい tbody を後ろに足す
    $.each(groups, function (g, group) {
        if (g > 0) {
            $body = $('<tbody>').insertAfter($body);
        }
        if (group.pref) {
            $('<tr class="snow-pref-row">').append(
                $('<th scope="rowgroup">').attr('colspan', columns).append($('<span class="snow-pref">').text(prefName(group.pref)))
            ).appendTo($body);
        }
        $.each(group.resorts, function (i, resort) {
            snowRow(resort, isOld).appendTo($body);
        });
    });

    showSnowSummary(data, isOld);
    $('#js-snow-table').prop('hidden', false);
    // それぞれの文は、幅が足りないときに文の切れ目で折り返す（CSS の .snow-note span）
    // 英語表示の日時は、データの updatedAt（日本時間）から「Dec 5, 22:09」の形で作る
    var updatedEn = timeLabelEn(data.updatedAt) + ' (Japan time)';
    $('#js-snow-note').empty().append(
        $('<span>').text(isOld
            ? L('最終更新は ' + data.updatedLabel + ' です。自動更新が止まっているようなので、最新の情報は公式サイトでご確認ください。',
                'Last updated ' + updatedEn + '. Automatic updates seem to have stopped, so please check the official websites for the latest information.')
            : L(data.updatedLabel + ' 時点の情報です。正確な情報は各スキー場の公式サイトでご確認ください。',
                'As of ' + updatedEn + '. For accurate information, please check each resort\'s official website.')),
        $('<span>').text(L('コースの欄は「滑走できるコース数/全コース数」です。', '"Runs" shows open runs / total runs.')),
        // 「例年」の数字の説明（表に「例年」が1つでも出ているときだけ）
        $('#js-snow-table .snow-usual').length ? $('<span>').text(usualNote()) : '',
        // 天気の出典（Open-Meteo のデータは CC BY 4.0。出典とライセンスへのリンクを載せる決まり）
        $('<span class="snow-credit">').append(
            L('天気データ：', 'Weather data: '),
            $('<a href="https://open-meteo.com/" target="_blank" rel="noopener">').text('Open-Meteo.com'),
            L('（', ' ('),
            $('<a target="_blank" rel="noopener">')
                .attr('href', L('https://creativecommons.org/licenses/by/4.0/deed.ja', 'https://creativecommons.org/licenses/by/4.0/deed.en'))
                .text('CC BY 4.0'),
            L('）', ')')
        )
    );
}

// 表の1行（スキー場1つ）を作る。isOld が true なら、古いデータなので「公式サイトを確認」にする
function snowRow(resort, isOld) {
    var status = SNOW_STATUS[isOld ? 'unknown' : resort.status] || SNOW_STATUS.unknown;

    // 読み取れなかったときの「公式サイトを確認」は、押すと公式サイトが開く
    var $status = status === SNOW_STATUS.unknown
        ? $('<a target="_blank" rel="noopener">').attr('href', resort.official)
        : $('<span>');
    $status.addClass('snow-status ' + status.className).text(L(status.label, status.en));

    // スキー場名は地図の点と同じく別のタブで開く（rel="opener" で「日本地図にもどる」が使える）
    var $name = $('<a class="snow-name" target="_blank" rel="opener">').attr('href', resort.page).text(resortName(resort));
    var $official = $('<a class="snow-official" target="_blank" rel="noopener">').attr('href', resort.official).text(L('公式', 'Official'));

    // 公式サイトが一時的に読めず、前回の情報を出しているときは、いつの情報かを小さく書く
    var $statusCell = $('<td>').append($status);
    if (!isOld && resort.readLabel && status !== SNOW_STATUS.unknown) {
        $statusCell.append($('<span class="snow-old">').text(
            L(resort.readLabel + 'の情報', 'As of ' + (timeLabelEn(resort.readAt) || resort.readLabel))));
    }

    // 積雪の右の列に、今日の天気と最高・最低気温（保存してある数日分の予報から今日の分を出す）
    // 最高気温の「℃」は、スマホでは幅を節約するため CSS で隠す（「0/-4℃」になる）
    var $weatherCell = $('<td class="snow-weather-cell">');
    var weather = todaysWeather(resort.weather);
    if (!isOld && weather) {
        $weatherCell.append(
            $('<span class="snow-weather">').append(weatherIcon(weather.icon), document.createTextNode(weatherLabel(weather))),
            $('<span class="snow-temp">').append(
                $('<span class="snow-temp-max">').append(weather.max, $('<span class="snow-temp-unit">').text('℃')),
                $('<span class="snow-temp-slash">').text('/'),
                $('<span class="snow-temp-min">').text(weather.min + '℃')
            )
        );
    } else {
        $weatherCell.text('—');
    }

    return $('<tr>').append(
        $('<th scope="row">').append($name, $official),
        $('<td class="snow-depth">').append(
            breakable(String((!isOld && resort.snow) || '—').replace(/〜/g, rangeMark()), rangeMark()),
            isOld ? '' : usualLines(resort)
        ),
        $weatherCell,
        $statusCell,
        $('<td class="snow-courses">').append(breakable((!isOld && resort.courses) || '—', '/'))
    );
}

// 天気の記号。雪は文字の「❄」、それ以外は線だけのアイコン（中が抜けたデザイン）。
// 名前は tools/update_snow.py の WEATHER_CODES と同じ。
// アイコンの形は Lucide（https://lucide.dev/）の sun, cloud-sun, cloud, cloud-rain, cloud-drizzle,
// cloud-fog, cloud-lightning を使っている。Lucide の利用条件（ISC License）：
//
//   ISC License
//
//   Copyright (c) 2026 Lucide Icons and Contributors
//
//   Permission to use, copy, modify, and/or distribute this software for any
//   purpose with or without fee is hereby granted, provided that the above
//   copyright notice and this permission notice appear in all copies.
//
//   THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
//   WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
//   MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR
//   ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
//   WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
//   ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF
//   OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.
var WEATHER_ICONS = {
    'sun': '<circle cx="12" cy="12" r="4"/><path d="M12 2v2"/><path d="M12 20v2"/>' +
        '<path d="m4.93 4.93 1.41 1.41"/><path d="m17.66 17.66 1.41 1.41"/><path d="M2 12h2"/>' +
        '<path d="M20 12h2"/><path d="m6.34 17.66-1.41 1.41"/><path d="m19.07 4.93-1.41 1.41"/>',
    'cloud-sun': '<path d="M12 2v2"/><path d="m4.93 4.93 1.41 1.41"/><path d="M20 12h2"/>' +
        '<path d="m19.07 4.93-1.41 1.41"/><path d="M15.947 12.65a4 4 0 0 0-5.925-4.128"/>' +
        '<path d="M13 22H7a5 5 0 1 1 4.9-6H13a3 3 0 0 1 0 6Z"/>',
    'cloud': '<path d="M17.5 19H9a7 7 0 1 1 6.71-9h1.79a4.5 4.5 0 1 1 0 9Z"/>',
    'rain': '<path d="M4 14.899A7 7 0 1 1 15.71 8h1.79a4.5 4.5 0 0 1 2.5 8.242"/>' +
        '<path d="M16 14v6"/><path d="M8 14v6"/><path d="M12 16v6"/>',
    'drizzle': '<path d="M4 14.899A7 7 0 1 1 15.71 8h1.79a4.5 4.5 0 0 1 2.5 8.242"/>' +
        '<path d="M8 19v1"/><path d="M8 14v1"/><path d="M16 19v1"/><path d="M16 14v1"/>' +
        '<path d="M12 21v1"/><path d="M12 16v1"/>',
    'fog': '<path d="M4 14.899A7 7 0 1 1 15.71 8h1.79a4.5 4.5 0 0 1 2.5 8.242"/>' +
        '<path d="M16 17H7"/><path d="M17 21H9"/>',
    'thunder': '<path d="M6 16.326A7 7 0 1 1 15.71 8h1.79a4.5 4.5 0 0 1 .5 8.973"/>' +
        '<path d="m13 12-3 5h4l-3 5"/>'
};

function weatherIcon(name) {
    if (WEATHER_ICONS.hasOwnProperty(name)) {
        return $('<svg class="snow-weather-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor"' +
            ' stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
            WEATHER_ICONS[name] + '</svg>');
    }
    // 雪は「❄」。名前が分からないとき（前の形のデータで、絵文字が入っているとき）はそのまま文字で出す
    return $('<span class="snow-weather-icon is-text" aria-hidden="true">').text(name === 'snow' ? '❄' : String(name || ''));
}

// 「110〜180cm」「105/110」を、細い画面では「〜」「/」の後ろでだけ折り返せるようにする（<wbr> を入れる）
function breakable(text, mark) {
    var $span = $('<span>');
    $.each(String(text).split(mark), function (i, part) {
        if (i > 0) {
            $span.append(document.createTextNode(mark), $('<wbr>'));
        }
        $span.append(document.createTextNode(part));
    });
    return $span;
}

// 日本時間の今日の日付（「2026-11-29」の形）
function todayInJapan() {
    return new Date(Date.now() + 9 * 60 * 60 * 1000).toISOString().slice(0, 10);
}

// 保存してある数日分の予報から、今日（日本時間）の分を探す（無ければ null）。
// GitHub の実行が遅れて日付が変わっても、前の日に保存した「今日の予報」を出せる。
// 1日分だけ保存していたころのデータ（配列でない形）にも対応
function todaysWeather(weather) {
    var days = Array.isArray(weather) ? weather : (weather ? [weather] : []);
    var today = todayInJapan();
    for (var i = 0; i < days.length; i++) {
        if (days[i] && days[i].date === today) {
            return days[i];
        }
    }
    return null;
}


/* ---------------------------------------------------------
   7-2. 例年とくらべる（いまの積雪が多いのか少ないのか）
   ・data/snow-normal.js の中身（window.SNOW_NORMAL）は、過去の冬に各スキー場の公式サイトが発表した
     積雪の、同じ時期の真ん中の値（tools/build_normal.py が作る。毎日は変わらない）
       days    … くらべる日（10日ごと。「12-01」の形）
       resorts … スキー場の id ごとに、days と同じ順番で並べた積雪 cm（分からない所は null）
     間の日は、前後の日の数字からまっすぐつないで計算する
   ・今も例年も「いちばん積雪が多い地点」でくらべる
   ・表（積雪の下）、表の上の1文、グラフの点線の3か所で使う
--------------------------------------------------------- */
// 例年を 1 としたとき、below 倍より少なければその言葉にする（上から順に見る）。
// label は表の積雪の下、sentence は表の上の1文（[前, 目立たせる言葉, 後ろ]）に使う
var SNOW_LEVELS = [
    { below: 0.5, label: 'かなり少ない', en: 'Far below usual', className: 'is-much-less',
        sentence: ['例年の今ごろより', 'かなり少なめ', 'です'], sentenceEn: 'far less snow than usual' },
    { below: 0.8, label: '少なめ', en: 'Below usual', className: 'is-less',
        sentence: ['例年の今ごろより', '少なめ', 'です'], sentenceEn: 'less snow than usual' },
    { below: 1.25, label: '例年なみ', en: 'About usual', className: 'is-usual',
        sentence: ['例年の今ごろと', '同じくらい', 'です'], sentenceEn: 'about as much snow as usual' },
    { below: 1.6, label: '多め', en: 'Above usual', className: 'is-more',
        sentence: ['例年の今ごろより', '多め', 'です'], sentenceEn: 'more snow than usual' },
    { below: Infinity, label: 'かなり多い', en: 'Far above usual', className: 'is-much-more',
        sentence: ['例年の今ごろより', 'かなり多め', 'です'], sentenceEn: 'far more snow than usual' }
];
var SNOW_SAME_CM = 10;  // 例年との差がこの cm より小さければ「例年なみ」（雪が少ない時期に、数 cm の差で大げさにならないように）

// そのスキー場の、その日（「2026-12-23」の形）の例年の積雪 cm。分からなければ null
function usualDepth(id, date) {
    var normal = window.SNOW_NORMAL;
    var values = normal && normal.resorts && normal.resorts[id];
    if (!values || !date) return null;
    var time = dateToTime(date);
    var startYear = Number(date.slice(0, 4)) - (Number(date.slice(5, 7)) >= 8 ? 0 : 1);  // その冬が始まった年
    var before = null;
    for (var i = 0; i < normal.days.length; i++) {
        var month = Number(normal.days[i].slice(0, 2));
        var point = {
            time: dateToTime((month >= 8 ? startYear : startYear + 1) + '-' + normal.days[i]),
            cm: values[i]
        };
        if (typeof point.cm !== 'number') {
            before = null;
            continue;
        }
        if (point.time === time) return point.cm;
        if (point.time > time) {
            return before ? before.cm + (point.cm - before.cm) * (time - before.time) / (point.time - before.time) : null;
        }
        before = point;
    }
    return null;
}

// ページに出すときは「約」なので、きりのいい数字にする（50cm までは5cm ごと、それより多ければ10cm ごと）
function roundUsual(cm) {
    var step = cm < 50 ? 5 : 10;
    return Math.round(cm / step) * step;
}

// いまの積雪 cm と例年の cm から、SNOW_LEVELS のどれかを選ぶ
function snowLevel(cm, usual) {
    if (Math.abs(cm - usual) < SNOW_SAME_CM) return SNOW_LEVELS[2];
    var last = SNOW_LEVELS.length - 1;
    for (var i = 0; i < last; i++) {
        if (cm < usual * SNOW_LEVELS[i].below) return SNOW_LEVELS[i];
    }
    return SNOW_LEVELS[last];
}

// 表の「10〜70cm」から、いちばん多い地点の 70 を取り出す（積雪の発表がなければ null）
function deepestCm(label) {
    var numbers = String(label || '').match(/\d+/g);
    return numbers ? Math.max.apply(null, numbers.map(Number)) : null;
}

// そのスキー場の「いま」と「例年」。くらべられなければ level は null
function compareWithUsual(resort) {
    var usual = usualDepth(resort.id, String(resort.readAt || (window.SNOW_DATA || {}).updatedAt || '').slice(0, 10));
    var cm = deepestCm(resort.snow);
    return {
        cm: cm,
        usual: usual,
        level: cm === null || usual === null ? null : snowLevel(cm, usual)
    };
}

// 「例年 約90cm」（表の積雪の下と、グラフの上に使う）
function usualLabel(cm) {
    return L('例年 約', 'Usual: ~') + roundUsual(cm) + 'cm';
}

// 表の積雪の下に出す「かなり少ない」と「例年 約90cm」
function usualLines(resort) {
    var result = compareWithUsual(resort);
    if (result.usual === null) return '';
    return [
        result.level ? $('<span class="snow-level">').addClass(result.level.className).text(L(result.level.label, result.level.en)) : '',
        $('<span class="snow-usual">').text(usualLabel(result.usual))
    ];
}

// 表の上の1文：「いまの雪は、例年の今ごろより かなり少なめ です」と、その内わけ
// スキー場ごとに「例年の何倍か」を出して、その真ん中の値で決める（1か所だけ極端でも引っぱられないように）
function showSnowSummary(data, isOld) {
    var ratios = [];
    var counts = { less: 0, usual: 0, more: 0 };
    $.each(isOld ? [] : data.resorts, function (i, resort) {
        var result = compareWithUsual(resort);
        if (!result.level || result.usual < SNOW_SAME_CM) return;
        ratios.push(result.cm / result.usual);
        counts[result.level.below < 1 ? 'less' : (result.level === SNOW_LEVELS[2] ? 'usual' : 'more')]++;
    });
    var $summary = $('#js-snow-summary');
    if (ratios.length < 3) {  // くらべられるスキー場が少なすぎるときは、何も言わない
        $summary.prop('hidden', true);
        return;
    }
    ratios.sort(function (a, b) {
        return a - b;
    });
    var middle = (ratios[Math.floor((ratios.length - 1) / 2)] + ratios[Math.ceil((ratios.length - 1) / 2)]) / 2;
    var level = snowLevel(middle * 100, 100);
    var $strong = $('<strong class="snow-level">').addClass(level.className);
    // それぞれのかたまりは、細い画面ではかたまりの切れ目で折り返す（CSS の .snow-summary span）
    $summary.empty().append(isEnglish()
        ? ['Right now there is ', $strong.text(level.sentenceEn)]
        : [$('<span>').text('いまの雪は、'), $('<span>').append(level.sentence[0], $strong.text(level.sentence[1]), level.sentence[2])]
    ).append(
        $('<span class="snow-summary-detail">').text(L(
            ratios.length + 'か所のうち　少なめ ' + counts.less + '・例年なみ ' + counts.usual + '・多め ' + counts.more,
            'Of ' + ratios.length + ' resorts: ' + counts.less + ' below, ' + counts.usual + ' about, ' + counts.more + ' above usual'))
    ).prop('hidden', false);
}

// 「例年」の数字が何かの説明（表の下とグラフの下に出す）
function usualNote() {
    var normal = window.SNOW_NORMAL;
    return L('「例年」は、過去の冬（' + normal.seasons[0] + '〜' + normal.seasons[1] + '年）に公式サイトが発表した、同じ時期の積雪の目安です（いちばん多い地点）。',
        '"Usual" is a guide based on snow depths the resorts\' official websites published at this time of year in past winters (' +
        normal.seasons[0] + '–' + normal.seasons[1] + '), at the deepest point.');
}


/* ---------------------------------------------------------
   8. 今シーズンの積雪グラフ（トップページの営業情報の表の下）
   ・data/snow-history.js の中身（window.SNOW_HISTORY）を、スキー場ごとの小さなグラフにして並べる
     data/snow-history.js は GitHub 上のプログラム（tools/update_snow.py）が毎日1行ずつ書き足す
     （AI は使っていないので、毎日更新されても料金はかからない）
   ・濃い線＝いちばん積雪が多い地点、薄い帯＝いちばん少ない地点までの幅
     灰色の点線＝例年の同じ時期（data/snow-normal.js。7-2 と同じ数字）
   ・縦の目盛り（cm）はどのグラフも同じ。横はシーズンの最初の記録の日から最新の日まで
   ・カーソルを乗せる／指でなぞる／キーボードの ← → で、その日の積雪が右上に出る
   ・グラフの高さは CSS の .chart-plot で決める。画面の幅が変わったら描き直す
--------------------------------------------------------- */
var DAY_MS = 24 * 60 * 60 * 1000;  // 1日の長さ（ミリ秒）

function setupSnowChart() {
    var $section = $('#snow-chart');
    var history = window.SNOW_HISTORY;
    var data = window.SNOW_DATA;
    // 読み込めなかったときは、グラフのかたまりごと隠れたまま
    if (!$section.length || !history || !$.isArray(history.days) || !data) return;

    var days = seasonDays(history.days);
    if (!days.length) return;

    var firstTime = dateToTime(days[0].date);
    var range = {  // 横軸：シーズンの最初の記録の日（0日目）から、最新の日（span 日目）まで
        first: days[0].date,
        last: days[days.length - 1].date,
        span: Math.max(1, Math.round((dateToTime(days[days.length - 1].date) - firstTime) / DAY_MS))
    };

    // スキー場ごとの記録（表と同じ順番）。points = [{ day: 何日目, date, low: 少ない地点, high: 多い地点 }, ...]
    var maxCm = 0;
    var charts = [];
    $.each(data.resorts, function (i, resort) {
        var points = [];
        $.each(days, function (j, day) {
            var value = day.snow && day.snow[resort.id];
            if ($.isArray(value) && value.length === 2) {
                points.push({
                    day: Math.round((dateToTime(day.date) - firstTime) / DAY_MS),
                    date: day.date,
                    low: Number(value[0]),
                    high: Number(value[1])
                });
                maxCm = Math.max(maxCm, Number(value[1]));
            }
        });
        // 例年の点線：グラフの横軸と同じ期間を、1日ずつ
        var usual = [];
        for (var d = 0; d <= range.span; d++) {
            var date = new Date(firstTime + d * DAY_MS).toISOString().slice(0, 10);
            var cm = usualDepth(resort.id, date);
            if (cm !== null) {
                usual.push({ day: d, cm: cm });
                if (points.length) maxCm = Math.max(maxCm, cm);
            }
        }
        charts.push({ resort: resort, points: points, usual: usual });
    });
    var scale = chartScale(maxCm);

    // 例年の数字がまだ1日もない時期（11月のはじめなど）は、点線の見方と下の説明も出さない
    var hasUsual = $.grep(charts, function (chart) {
        return chart.usual.length > 0;
    }).length > 0;
    $section.find('.chart-key-usual').parent().toggle(hasUsual);

    // スキー場ごとのカード：上にスキー場名と積雪の数字、下にグラフ
    // （JP / EN の切りかえで作り直すときも、ここで前のカードを消してから作る）
    var $grid = $('#js-chart-grid').empty();
    $.each(charts, function (i, chart) {
        chart.$value = $('<span class="chart-value">');
        chart.$date = $('<span class="chart-date">');
        var $card = $('<figure class="chart-card">').append(
            $('<figcaption class="chart-head">').append(
                $('<span class="chart-name">').text(resortName(chart.resort)),
                $('<span class="chart-reading">').append(chart.$value, chart.$date)
            )
        ).appendTo($grid);
        if (chart.usual.length) {  // 右上の数字と同じ日の「例年 約90cm」（はじめは最新の日）
            chart.$usual = $('<p class="chart-usual">').text(chartUsualText(chart, range.span)).appendTo($card);
        }

        if (!chart.points.length) {
            chart.$value.text('—');
            // 細い画面では「まだ積雪の発表が／ありません」の切れ目で折り返す（CSS の .chart-empty span）
            $card.append($('<p class="chart-empty">').append(
                $('<span>').text(L('まだ積雪の発表が', 'No snow depth')),
                $('<span>').text(L('ありません', 'reported yet'))
            ));
            return;
        }
        chart.$plot = $('<div class="chart-plot" tabindex="0">')
            .attr('aria-label', L(chart.resort.name + 'の積雪グラフ（← → キーで日付を動かせます）',
                resortName(chart.resort) + ' snow depth chart (use the ← → keys to change the date)'))
            .appendTo($card);
        chart.current = chart.points.length - 1;  // 右上に出している記録の番号（ふだんは最新の日）
        setupChartPointer(chart);
    });

    function drawAll() {
        $.each(charts, function (i, chart) {
            if (chart.$plot) {
                drawSnowChart(chart, scale, range);
            }
        });
    }

    $section.prop('hidden', false);  // 先に表示してから、幅を測って描く
    drawAll();

    // 画面の幅が変わったら描き直す（スマホを横向きにしたときなど）。
    // 「.snowChart」の名前を付けておき、作り直すときは前の分を外してから付け直す（二重にならないように）
    var lastWidth = $grid.width();
    var timer = null;
    $(window).off('resize.snowChart').on('resize.snowChart', function () {
        clearTimeout(timer);
        timer = setTimeout(function () {
            if ($grid.width() !== lastWidth) {
                lastWidth = $grid.width();
                drawAll();
            }
        }, 150);
    });

    // スマホ：グラフ以外の場所を触ったら、右上の数字を最新の日に戻す
    $(document).off('pointerdown.snowChart').on('pointerdown.snowChart', function (e) {
        if (e.originalEvent.pointerType === 'mouse') return;
        $.each(charts, function (i, chart) {
            if (chart.$plot && !$(e.target).closest(chart.$plot).length) {
                showChartPoint(chart, chart.points.length - 1, false);
            }
        });
    });

    buildChartTable(charts, days);

    $('#js-chart-note').empty().append(
        $('<span>').text(L('各スキー場の公式サイトが発表した積雪を、1日1回記録しています（' +
            shortDate(range.first) + '〜' + shortDate(range.last) + '）。',
            'Snow depths published on each resort\'s official website, recorded once a day (' +
            shortDate(range.first) + '–' + shortDate(range.last) + ').')),
        $('<span>').text(L('グラフにカーソルを乗せる（スマホは指でなぞる）と、その日の積雪が出ます。',
            'Hover over a chart (or trace it with your finger on a phone) to see that day\'s snow depth.')),
        $('<span>').text(L('縦の目盛りはどのグラフも同じです。', 'All charts use the same vertical scale.')),
        hasUsual ? $('<span>').text(usualNote()) : ''
    );
}

// グラフの day 日目の例年（「例年 約90cm」）。例年の数字がない日（11月など）は「例年 —」
function chartUsualText(chart, day) {
    var usual = $.grep(chart.usual, function (p) {
        return p.day === day;
    })[0];
    return usual ? usualLabel(usual.cm) : L('例年 —', 'Usual: —');
}

// グラフ1つを描く（SVG）。入るのは数字と日付だけなので、文字列で組み立てる
function drawSnowChart(chart, scale, range) {
    var $plot = chart.$plot;
    var width = Math.round($plot.width());
    var height = Math.round($plot.height());
    var compact = width < 220;  // スマホで2列のとき：目盛りの数字のための余白を狭くする
    var m = { top: 8, right: compact ? 6 : 10, bottom: compact ? 18 : 22, left: compact ? 24 : 32 };
    var plotW = Math.max(1, width - m.left - m.right);
    var plotH = Math.max(1, height - m.top - m.bottom);
    var x = function (day) {
        return m.left + day / range.span * plotW;
    };
    var y = function (cm) {
        return m.top + plotH - Math.min(cm, scale.max) / scale.max * plotH;
    };
    var bottomY = height - (compact ? 4 : 6);  // 下の日付の文字の位置
    var svg = [];

    // 横の目盛り線と cm の数字（線は 0.5 ずらすと 1px でくっきり描ける）
    for (var cm = 0; cm <= scale.max; cm += scale.step) {
        var gy = Math.round(y(cm)) + 0.5;
        svg.push('<line class="chart-gridline" x1="' + m.left + '" x2="' + (width - m.right) + '" y1="' + gy + '" y2="' + gy + '"/>');
        svg.push('<text class="chart-tick" x="' + (m.left - 5) + '" y="' + (gy + 4) + '" text-anchor="end">' + cm + '</text>');
    }

    // 下の日付：シーズンの最初の日と最新の日。その間の月の始め（1日）は、ほかの日付と重ならなければ「12月」のように出す
    var leftX = x(0);
    var rightX = x(range.span);
    svg.push('<text class="chart-tick" x="' + leftX + '" y="' + bottomY + '">' + shortDate(range.first) + '</text>');
    svg.push('<text class="chart-tick" x="' + rightX + '" y="' + bottomY + '" text-anchor="end">' + shortDate(range.last) + '</text>');
    var lastLabelX = leftX + 30;
    $.each(monthStarts(range.first, range.last), function (i, month) {
        var mx = x(Math.round((dateToTime(month.date) - dateToTime(range.first)) / DAY_MS));
        if (mx - 14 > lastLabelX && mx + 14 < rightX - 32) {
            svg.push('<text class="chart-tick" x="' + mx + '" y="' + bottomY + '" text-anchor="middle">' + month.label + '</text>');
            lastLabelX = mx + 14;
        }
    });

    // 例年の点線（今年の線の下に描く）。例年が分からない日は、線をつながない
    $.each(splitSegments(chart.usual), function (i, segment) {
        svg.push('<polyline class="chart-usual-line" points="' + $.map(segment, function (p) {
            return x(p.day).toFixed(1) + ',' + y(p.cm).toFixed(1);
        }).join(' ') + '"/>');
    });

    // 帯（少ない地点〜多い地点）と線（多い地点）。記録がとぎれた日は、線をつながない
    $.each(splitSegments(chart.points), function (i, segment) {
        if (segment.length === 1) {  // 前後の日の記録がない1日だけの記録は、点で出す
            svg.push('<circle class="chart-dot" cx="' + x(segment[0].day) + '" cy="' + y(segment[0].high) + '" r="4"/>');
            return;
        }
        var top = $.map(segment, function (p) {
            return x(p.day).toFixed(1) + ',' + y(p.high).toFixed(1);
        });
        var bottom = $.map(segment.slice().reverse(), function (p) {
            return x(p.day).toFixed(1) + ',' + y(p.low).toFixed(1);
        });
        svg.push('<polygon class="chart-band" points="' + top.concat(bottom).join(' ') + '"/>');
        svg.push('<polyline class="chart-line" points="' + top.join(' ') + '"/>');
    });

    // 最新の記録の点
    var latest = chart.points[chart.points.length - 1];
    svg.push('<circle class="chart-dot" cx="' + x(latest.day) + '" cy="' + y(latest.high) + '" r="4"/>');

    // カーソルを乗せたときの縦線と点（ふだんは隠しておく）
    svg.push('<line class="chart-cross" y1="' + m.top + '" y2="' + (m.top + plotH) + '" visibility="hidden"/>');
    svg.push('<circle class="chart-dot chart-cross-dot" r="4" visibility="hidden"/>');

    $plot.html('<svg width="' + width + '" height="' + height + '" viewBox="0 0 ' + width + ' ' + height +
        '" aria-hidden="true" focusable="false">' + svg.join('') + '</svg>');
    chart.geometry = { left: m.left, plotW: plotW, span: range.span, x: x, y: y };
    showChartPoint(chart, chart.current, chart.crossShown);  // 描き直しても、表示中の日はそのまま
}

// カーソル・指・キーボードで、その日の積雪を右上に出す
function setupChartPointer(chart) {
    var $plot = chart.$plot;
    var latest = function () {
        return chart.points.length - 1;
    };

    // カーソルの横の位置に、いちばん近い記録の番号（記録がない日なら、近くの日の記録に吸い付く）
    function nearest(clientX) {
        var g = chart.geometry;
        var day = (clientX - $plot[0].getBoundingClientRect().left - g.left) / g.plotW * g.span;
        var best = 0;
        $.each(chart.points, function (i, p) {
            if (Math.abs(p.day - day) < Math.abs(chart.points[best].day - day)) {
                best = i;
            }
        });
        return best;
    }

    $plot.on('pointermove pointerdown', function (e) {
        if (chart.geometry) {
            showChartPoint(chart, nearest(e.originalEvent.clientX), true);
        }
    }).on('pointerleave', function (e) {
        // 指の場合は、離しても数字を残す（グラフ以外を触ったら戻す：setupSnowChart の中）
        if (e.originalEvent.pointerType === 'mouse') {
            showChartPoint(chart, latest(), false);
        }
    }).on('focus', function () {
        showChartPoint(chart, chart.current, true);
    }).on('blur', function () {
        showChartPoint(chart, latest(), false);
    }).on('keydown', function (e) {
        var move = e.key === 'ArrowLeft' ? -1 : (e.key === 'ArrowRight' ? 1 : 0);
        if (move) {
            e.preventDefault();
            showChartPoint(chart, Math.min(latest(), Math.max(0, chart.current + move)), true);
        }
    });
}

// index 番目の記録を右上の数字に出す。withCross が true なら、グラフにも縦線と点を出す
function showChartPoint(chart, index, withCross) {
    var point = chart.points[index];
    chart.current = index;
    chart.crossShown = !!withCross;
    chart.$value.text(rangeText(point.low, point.high) + 'cm');
    chart.$date.text(shortDate(point.date));
    if (chart.$usual) {
        chart.$usual.text(chartUsualText(chart, point.day));
    }

    var $svg = chart.$plot.find('svg');
    var cross = $svg.find('.chart-cross')[0];
    var dot = $svg.find('.chart-cross-dot')[0];
    if (!chart.geometry || !cross || !dot) return;
    var cx = chart.geometry.x(point.day);
    cross.setAttribute('x1', cx);
    cross.setAttribute('x2', cx);
    dot.setAttribute('cx', cx);
    dot.setAttribute('cy', chart.geometry.y(point.high));
    cross.setAttribute('visibility', withCross ? 'visible' : 'hidden');
    dot.setAttribute('visibility', withCross ? 'visible' : 'hidden');
}

// グラフと同じ数字の表（「毎日の積雪を表で見る」を開くと出る）。新しい日が上
function buildChartTable(charts, days) {
    var $head = $('<tr>').append($('<th scope="col">').text(L('日付', 'Date')));
    $.each(charts, function (i, chart) {
        $head.append($('<th scope="col">').text(resortName(chart.resort)));
    });
    var $body = $('<tbody>');
    // いちばん上の行：最新の日と同じ時期の、例年の積雪（1か所でも分かるときだけ）
    var latest = days[days.length - 1].date;
    var known = 0;
    var $usual = $('<tr class="chart-table-usual">').append($('<th scope="row">').append(
        document.createTextNode(L('例年', 'Usual')),
        $('<span class="chart-table-when">').text(L(shortDate(latest) + 'ごろ', 'around ' + shortDate(latest)))
    ));
    $.each(charts, function (i, chart) {
        var cm = usualDepth(chart.resort.id, latest);
        known += cm === null ? 0 : 1;
        $usual.append($('<td>').text(cm === null ? '—' : String(roundUsual(cm))));
    });
    if (known) {
        $body.append($usual);
    }
    for (var d = days.length - 1; d >= 0; d--) {
        var day = days[d];
        var $row = $('<tr>').append($('<th scope="row">').text(shortDate(day.date)));
        $.each(charts, function (i, chart) {
            var value = day.snow && day.snow[chart.resort.id];
            $row.append($('<td>').text($.isArray(value) ? rangeText(value[0], value[1]) : '—'));
        });
        $body.append($row);
    }
    $('#js-chart-table').empty().append(
        $('<caption>').text(L('毎日の積雪（cm）。新しい日が上です', 'Daily snow depth (cm), newest first')),
        $('<thead>').append($head),
        $body
    );
}

// 今シーズン（10月1日から）の記録だけを、日付の順に並べる。シーズンは、いちばん新しい記録の日で決める
function seasonDays(days) {
    var sorted = $.grep(days, function (day) {
        return day && /^\d{4}-\d{2}-\d{2}$/.test(day.date);
    }).sort(function (a, b) {
        return a.date < b.date ? -1 : (a.date > b.date ? 1 : 0);
    });
    if (!sorted.length) return [];
    var last = sorted[sorted.length - 1].date;
    var year = Number(last.slice(0, 4));
    var start = (Number(last.slice(5, 7)) >= 10 ? year : year - 1) + '-10-01';
    return $.grep(sorted, function (day) {
        return day.date >= start;
    });
}

// 縦の目盛り：いちばん多い積雪が入る、きりのいい数字。線は3〜4本（0〜300cm なら 100cm ごと）
function chartScale(maxCm) {
    var steps = [10, 20, 50, 100, 200, 500, 1000];
    for (var i = 0; i < steps.length; i++) {
        if (maxCm <= steps[i] * 3 || i === steps.length - 1) {
            return { step: steps[i], max: Math.max(steps[i], Math.ceil(maxCm / steps[i]) * steps[i]) };
        }
    }
}

// 記録が1日以上とぎれたところで分ける（とぎれた日を線でつながないように）
function splitSegments(points) {
    var segments = [];
    $.each(points, function (i, point) {
        if (i === 0 || point.day - points[i - 1].day > 1) {
            segments.push([]);
        }
        segments[segments.length - 1].push(point);
    });
    return segments;
}

// first の次の日から last までの、月の始め（1日）。[{ date: '2026-12-01', label: '12月' }, ...]
function monthStarts(first, last) {
    var list = [];
    var year = Number(first.slice(0, 4));
    var month = Number(first.slice(5, 7));
    for (;;) {
        month++;
        if (month > 12) {
            month = 1;
            year++;
        }
        var date = year + '-' + (month < 10 ? '0' : '') + month + '-01';
        if (date > last) return list;
        list.push({ date: date, label: L(month + '月', MONTHS_EN[month - 1]) });
    }
}

// 「2026-12-05」→ 2026年12月5日0時（世界標準時）のミリ秒。日数の引き算に使う
function dateToTime(date) {
    return Date.UTC(Number(date.slice(0, 4)), Number(date.slice(5, 7)) - 1, Number(date.slice(8, 10)));
}

// 「2026-12-05」→「12/5」
function shortDate(date) {
    return Number(date.slice(5, 7)) + '/' + Number(date.slice(8, 10));
}

// 18, 65 →「18〜65」（英語表示は「18–65」）、70, 70 →「70」
function rangeText(low, high) {
    return low === high ? String(high) : low + rangeMark() + high;
}


/* ---------------------------------------------------------
   9. お問い合わせ（トップページのいちばん下）
   ・「お問い合わせ」ボタンを押すと、お名前・メールアドレス・ご用件の欄が開く（HTML の <details>）
   ・送信は Web3Forms（https://web3forms.com/）。管理人へのメールは Web3Forms が送る
     届け先のメールアドレスはページに書かない。index.html の access_key（アクセスキー）が届け先の代わり
   ・送ってもページは移らず、送信ボタンの下に「送信しました」などを出す
   ・JavaScript が動かない古いブラウザでは、ふつうのフォームとして Web3Forms のページに移って送られる
--------------------------------------------------------- */
var CONTACT_MESSAGES = {  // [日本語, 英語]
    sending: ['送信しています…', 'Sending…'],
    done: ['送信しました。お問い合わせありがとうございます。', 'Sent! Thank you for your message.'],
    failed: ['送信できませんでした。時間をおいて、もう一度お試しください。', 'Your message couldn\'t be sent. Please wait a moment and try again.'],
    notReady: ['お問い合わせは準備中です。', 'The contact form isn\'t ready yet.']
};

// Web3Forms のアクセスキーの形（8-4-4-4-12 文字の英数字）
var CONTACT_KEY_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

function setupContactForm() {
    var $form = $('#js-contact-form');
    if (!$form.length) return;
    var $status = $('#js-contact-status');
    var $submit = $form.find('.contact-submit');

    // 送信ボタンの下に出す文。JP / EN を切りかえたら、同じ文を選んだ言語で出し直す
    var shown = null;
    function showStatus(key, isError) {
        var message = CONTACT_MESSAGES[key];
        shown = { key: key, isError: Boolean(isError) };
        $status.text(L(message[0], message[1])).toggleClass('is-error', Boolean(isError));
    }
    onLanguageChange(function () {
        if (shown) showStatus(shown.key, shown.isError);
    });

    // 空欄やメールアドレスの形のまちがいは、ブラウザが送る前に教えてくれる（HTML の required と type="email"）
    $form.on('submit', function (event) {
        if (!window.fetch) return;  // とても古いブラウザ：ふつうのフォームとして送る
        event.preventDefault();  // ページを移らずに、ここで送る

        // 入力欄の中身を { name: 'お名前', email: '…', message: '…', … } の形にまとめる
        // （チェックの入っていない botcheck は入らない）
        var data = {};
        $.each($form.serializeArray(), function (i, field) {
            data[field.name] = field.value;
        });

        // ロボットよけの欄にチェックが入っていたら、送ったふりだけして何もしない
        if (data.botcheck) {
            $form[0].reset();
            showStatus('done');
            return;
        }

        // アクセスキーがまだ入っていなければ送らない
        if (!CONTACT_KEY_PATTERN.test(data.access_key || '')) {
            showStatus('notReady', true);
            return;
        }

        $submit.prop('disabled', true);
        showStatus('sending');

        fetch($form.attr('action'), {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
            body: JSON.stringify(data)
        })
            .then(function (response) {
                return response.json();
            })
            .then(function (result) {
                if (!result.success) throw new Error(result.message);
                $form[0].reset();
                showStatus('done');
            })
            .catch(function () {
                showStatus('failed', true);
            })
            .then(function () {
                $submit.prop('disabled', false);  // 送り終わったら、また押せるようにする
            });
    });
}


/* ---------------------------------------------------------
   10. スキー場ニュース（トップページのタイトルの下）
   ・中身は data/news.js（tools/update_news.py が1日に何回か、公式サイトのお知らせから自動で作る）。
     どのお知らせを載せるか、どれを先に出すかは tools/news_rules.py で決めている
   ・パソコンは3枚、タブレットは2枚、スマホは1枚ならべて、少しずつ動かす（slick という道具を使う）。
     カーソルを乗せているあいだと、「止める」を押したあとは動かない
   ・期限（until）を過ぎたニュースは出さない。1つもなければ、欄ごと消してタイトルを真ん中に戻す
   ・slick が読み込めなかったときは、指やマウスで横にずらして見られる
--------------------------------------------------------- */
var NEWS_SECONDS = 6;  // 何秒ごとに次のニュースへ動かすか

function setupNews() {
    var $news = $('#js-news');
    if (!$news.length) return;
    var data = window.SKI_NEWS || { items: [] };
    var today = todayInJapan();
    var items = $.grep(data.items, function (item) {
        return item.until >= today;
    });
    if (!items.length) {
        $news.remove();
        $('#js-hero').removeClass('has-news');
        return;
    }

    var $slider = $('#js-news-slider').append($.map(items, function (item) {
        return newsSlide(item, data.kinds[item.kind], today).get();
    }));
    $('#js-news-note').text(L(
        '各スキー場の公式サイトのお知らせを、自動で集めています（' + newsTime(data.updatedAt) + ' 更新）',
        'Headlines from the resorts\' official sites, in Japanese. Updated ' + timeLabelEn(data.updatedAt) + ' (Japan time)'
    ));
    $news.addClass('is-ready');

    if (!$.fn.slick) {
        $('#js-news-controls').remove();
        return;
    }
    // 画面の動きを減らす設定にしている人には、自動では動かさない（‹ › で動かせる）
    var autoplay = !(window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches);
    $slider.on('init reInit breakpoint beforeChange', function (e, slick, current, next) {
        var position = e.type === 'beforeChange' ? next : slick.currentSlide;
        $('#js-news-count').text((position + 1) + ' / ' + items.length);
        // 全部が1度に見えているときは、動かすボタンはいらない
        $news.toggleClass('is-still', items.length <= slick.options.slidesToShow);
    }).slick({
        rows: 0,
        slidesToShow: Math.min(3, items.length),
        responsive: [
            { breakpoint: 1101, settings: { slidesToShow: Math.min(2, items.length) } },
            { breakpoint: 701, settings: { slidesToShow: 1 } }
        ],
        prevArrow: $('#js-news-prev'),
        nextArrow: $('#js-news-next'),
        speed: 800,
        autoplay: autoplay,
        autoplaySpeed: NEWS_SECONDS * 1000
    });

    var stopped = false;
    $('#js-news-stop').toggle(autoplay).on('click', function () {
        stopped = !stopped;
        $slider.slick(stopped ? 'slickPause' : 'slickPlay');
        $(this).text(stopped ? L('動かす', 'Play') : L('止める', 'Pause'));
    });
}

// ニュース1枚（押すと、公式サイトのお知らせが別のタブで開く）
function newsSlide(item, kind, today) {
    var $meta = $('<span>', { 'class': 'news-meta' }).append(
        $('<span>', { 'class': 'news-kind is-' + item.kind, text: L(kind.ja, kind.en) }),
        $('<span>', { 'class': 'news-resort', text: L(item.name, item.nameEn) }),
        $('<span>', { 'class': 'news-date', text: newsDate(item, today) })
    );
    return $('<div>', { 'class': 'news-slide' }).append(
        $('<a>', { 'class': 'news-card', href: item.url, target: '_blank', rel: 'noopener' }).append(
            $meta, $('<span>', { 'class': 'news-text', lang: 'ja', text: item.title })
        )
    );
}

// お知らせが出た日。前に出た予告（「1月8日はリフト無料」など）は、出た日のかわりに「もうすぐ」と出す
function newsDate(item, today) {
    if (item.start) {
        return item.start > today ? L('もうすぐ', 'Soon') : L('実施中', 'On now');
    }
    return isEnglish() ? timeLabelEn(item.date).split(',')[0] : shortDate(item.date);
}

// 「2026-12-29T20:05:11+09:00」→「12/29 20:05」
function newsTime(iso) {
    return shortDate(iso) + ' ' + iso.slice(11, 16);
}

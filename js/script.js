/* =========================================================
   スキー場絶景集  script.js（jQuery）
   1. 日本地図のスポット（トップページ）
   2. 「日本地図へ」のスクロール・地図や写真がふわっと出てくる動き
   3. 右側のタブ（トップページ）
   4. 写真の拡大表示＝ライトボックス（スキー場ページ）
   5. 「日本地図にもどる」ボタン（スキー場ページ）
   6. 訪問数（トップページのプロフィール写真をクリック）
   7. 本日のスキー場営業情報（トップページの日本地図の下の表）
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
    });
} else {
    // jQuery が読み込めなかったとき（ネットにつながっていないときなど）は、
    // CSS で隠している地図や写真をそのまま表示する
    document.documentElement.className += ' no-jquery';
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
            $toast.html('スキー場以外の絶景集は準備中です。<br>お楽しみに！')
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

    // 見出しに写真の枚数を表示（写真を増やすと自動で変わる）
    $('#js-photo-count').text('全' + $links.length + '枚');

    // 大きい写真の読み込みが終わったら、ふわっと表示
    $image.on('load', function () {
        $(this).stop(true).animate({ opacity: 1 }, 250);
    });

    function show(index) {
        current = (index + $links.length) % $links.length; // 最後の次は最初に戻る
        var $link = $links.eq(current);
        var src = $link.attr('href');

        $count.text((current + 1) + ' / ' + $links.length);

        if ($image.attr('src') === src) {
            $image.stop(true).css('opacity', 1);
            return;
        }
        $image.stop(true).css('opacity', 0).attr({
            src: src,
            alt: $link.find('img').attr('alt')
        });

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

    $('#js-profile-photo').on('click', function () {
        // 出ているときはしまう
        if ($counter.is(':visible')) {
            $counter.stop(true, true).slideUp(200);
            return;
        }

        $counter.text('訪問数を読み込み中…').stop(true, true).slideDown(200);

        $.getJSON(GOATCOUNTER_TOTAL_URL)
            .done(function (data) {
                // data.count は「1,234」のような3桁区切りの文字列
                $counter.text('これまでの訪問数：' + data.count);
            })
            .fail(function () {
                $counter.text('訪問数を読み込めませんでした');
            });
    });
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
    full: { label: '全面可', className: 'is-full' },
    mostly: { label: '大部分可', className: 'is-mostly' },
    partial: { label: '一部可', className: 'is-partial' },
    closed: { label: 'クローズ', className: 'is-closed' },
    unknown: { label: '公式サイトを確認', className: 'is-unknown' }
};
var SNOW_MAX_AGE_DAYS = 3;  // これより古いデータは表示しない

function setupSnowTable() {
    var $rows = $('#js-snow-rows');
    var data = window.SNOW_DATA;
    if (!$rows.length || !data) return;  // 読み込めなければ HTML に書いてあるお知らせのまま

    var ageDays = (Date.now() - new Date(data.updatedAt).getTime()) / (24 * 60 * 60 * 1000);
    var isOld = !(ageDays <= SNOW_MAX_AGE_DAYS);

    $.each(data.resorts, function (i, resort) {
        var status = SNOW_STATUS[isOld ? 'unknown' : resort.status] || SNOW_STATUS.unknown;

        // 読み取れなかったときの「公式サイトを確認」は、押すと公式サイトが開く
        var $status = status === SNOW_STATUS.unknown
            ? $('<a target="_blank" rel="noopener">').attr('href', resort.official)
            : $('<span>');
        $status.addClass('snow-status ' + status.className).text(status.label);

        // スキー場名は地図の点と同じく別のタブで開く（rel="opener" で「日本地図にもどる」が使える）
        var $name = $('<a class="snow-name" target="_blank" rel="opener">').attr('href', resort.page).text(resort.name);
        var $official = $('<a class="snow-official" target="_blank" rel="noopener">').attr('href', resort.official).text('公式');

        // 公式サイトが一時的に読めず、前回の情報を出しているときは、いつの情報かを小さく書く
        var $statusCell = $('<td>').append($status);
        if (!isOld && resort.readLabel && status !== SNOW_STATUS.unknown) {
            $statusCell.append($('<span class="snow-old">').text(resort.readLabel + 'の情報'));
        }

        // 積雪の右の列に、今日の天気と最高・最低気温（保存してある数日分の予報から今日の分を出す）
        // 最高気温の「℃」は、スマホでは幅を節約するため CSS で隠す（「0/-4℃」になる）
        var $weatherCell = $('<td class="snow-weather-cell">');
        var weather = todaysWeather(resort.weather);
        if (!isOld && weather) {
            $weatherCell.append(
                $('<span class="snow-weather">').append(weatherIcon(weather.icon), document.createTextNode(weather.label)),
                $('<span class="snow-temp">').append(
                    $('<span class="snow-temp-max">').append(weather.max, $('<span class="snow-temp-unit">').text('℃')),
                    $('<span class="snow-temp-slash">').text('/'),
                    $('<span class="snow-temp-min">').text(weather.min + '℃')
                )
            );
        } else {
            $weatherCell.text('—');
        }

        $('<tr>').append(
            $('<th scope="row">').append($name, $official),
            $('<td class="snow-depth">').append(breakable((!isOld && resort.snow) || '—', '〜')),
            $weatherCell,
            $statusCell,
            $('<td class="snow-courses">').append(breakable((!isOld && resort.courses) || '—', '/'))
        ).appendTo($rows);
    });

    $('#js-snow-table').prop('hidden', false);
    // それぞれの文は、幅が足りないときに文の切れ目で折り返す（CSS の .snow-note span）
    $('#js-snow-note').empty().append(
        $('<span>').text(isOld
            ? '最終更新は ' + data.updatedLabel + ' です。自動更新が止まっているようなので、最新の情報は公式サイトでご確認ください。'
            : data.updatedLabel + ' 時点の情報です。正確な情報は各スキー場の公式サイトでご確認ください。'),
        $('<span>').text('コースの欄は「滑走できるコース数/全コース数」です。'),
        // 天気の出典（Open-Meteo のデータは CC BY 4.0。出典とライセンスへのリンクを載せる決まり）
        $('<span class="snow-credit">').append(
            '天気データ：',
            $('<a href="https://open-meteo.com/" target="_blank" rel="noopener">').text('Open-Meteo.com'),
            '（',
            $('<a href="https://creativecommons.org/licenses/by/4.0/deed.ja" target="_blank" rel="noopener">').text('CC BY 4.0'),
            '）'
        )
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

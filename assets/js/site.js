/* Muros Lab. — 사이트 동작 (헤더, 슬라이드, 소식 필터, 논문 검색, 영상, 사진 보기) */
(function () {
  'use strict';

  var doc = document;
  var preview = doc.documentElement.dataset.preview === '1';
  var reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var $ = function (sel, root) { return (root || doc).querySelector(sel); };
  var $$ = function (sel, root) { return Array.prototype.slice.call((root || doc).querySelectorAll(sel)); };

  /* ----- 헤더: 스크롤하면 어두운 띠로 ----- */
  var header = $('#site-header');
  if (header) {
    var onScroll = function () { header.classList.toggle('is-scrolled', window.scrollY > 24); };
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
  }

  /* ----- 맨 위로 -----
     부드럽게 올라갑니다. 브라우저의 자체 부드러운 스크롤은 환경에 따라 늦게 시작되거나 멈추는 경우가 있어서,
     위치를 직접 조금씩 옮기고, 정해진 시간이 지나면 반드시 맨 위에 있도록 마무리합니다. */
  var instantOk = true;                       // behavior: 'instant' 를 모르는 옛 브라우저 구분
  try { window.scrollTo({ top: window.scrollY, left: window.scrollX, behavior: 'instant' }); } catch (err) { instantOk = false; }
  var setScroll = function (y) {
    if (instantOk) { window.scrollTo({ top: y, left: 0, behavior: 'instant' }); } else { window.scrollTo(0, y); }
  };
  var scrollToTop = function () {
    var root = doc.documentElement;
    var from = window.scrollY;
    if (from <= 0) { return; }
    if (reduceMotion) { setScroll(0); return; }
    var duration = Math.min(700, Math.max(350, from * 0.35));   // 거리에 따라 0.35~0.7초
    var startTime = null;
    var stopped = false;
    var finished = false;
    var stop = function () { stopped = true; };                  // 도중에 직접 스크롤하면 멈춥니다.
    var finish = function (toTop) {
      if (finished) { return; }
      finished = true;
      if (toTop) { setScroll(0); }
      if (!instantOk) { root.style.scrollBehavior = ''; }
      window.removeEventListener('wheel', stop);
      window.removeEventListener('touchstart', stop);
      window.removeEventListener('keydown', stop);
    };
    var step = function (now) {
      if (finished) { return; }
      if (stopped) { finish(false); return; }
      if (startTime === null) { startTime = now; }
      var t = Math.min(1, (now - startTime) / duration);
      var eased = 1 - Math.pow(1 - t, 3);                        // 처음엔 빠르게, 끝에서 천천히
      setScroll(Math.round(from * (1 - eased)));
      if (t < 1) { window.requestAnimationFrame(step); } else { finish(true); }
    };
    if (!instantOk) { root.style.scrollBehavior = 'auto'; }      // 옛 브라우저에서만: 브라우저 효과가 겹치지 않게
    window.addEventListener('wheel', stop, { passive: true });
    window.addEventListener('touchstart', stop, { passive: true });
    window.addEventListener('keydown', stop);
    window.requestAnimationFrame(step);
    window.setTimeout(function () { finish(!stopped); }, duration + 400);   // 화면 갱신이 느려도 반드시 마무리
  };
  $$('[data-to-top]').forEach(function (link) {
    link.addEventListener('click', function (e) {
      e.preventDefault();
      scrollToTop();
    });
  });

  /* ----- 모바일 메뉴 ----- */
  var toggle = $('.nav-toggle');
  var nav = $('#site-nav');
  if (toggle && nav) {
    var setOpen = function (open) {
      nav.classList.toggle('is-open', open);
      toggle.setAttribute('aria-expanded', String(open));
      toggle.setAttribute('aria-label', open ? 'Close menu' : 'Open menu');
    };
    toggle.addEventListener('click', function () { setOpen(!nav.classList.contains('is-open')); });
    doc.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && nav.classList.contains('is-open')) { setOpen(false); toggle.focus(); }
    });
  }

  /* ----- 가로 슬라이드 (첫 화면 큰 슬라이드, 연구 하이라이트) ----- */
  $$('[data-carousel]').forEach(function (root) {
    var track = $('[data-track]', root);
    if (!track) return;
    var slides = $$('[data-slide]', track);
    var prev = $('[data-prev]', root);
    var next = $('[data-next]', root);
    var dotsBox = $('[data-dots]', root);
    var dots = [];
    var behavior = reduceMotion ? 'auto' : 'smooth';

    var step = function () {
      if (slides.length < 2) return track.clientWidth;
      return slides[1].offsetLeft - slides[0].offsetLeft;
    };
    var index = function () { return Math.round(track.scrollLeft / Math.max(step(), 1)); };
    var maxScroll = function () { return track.scrollWidth - track.clientWidth; };
    var go = function (i) {
      var x = Math.max(0, Math.min(i * step(), maxScroll()));
      track.scrollTo({ left: x, behavior: behavior });
    };
    var update = function () {
      var i = index();
      if (prev) prev.disabled = track.scrollLeft <= 2;
      if (next) next.disabled = track.scrollLeft >= maxScroll() - 2;
      dots.forEach(function (d, n) { d.setAttribute('aria-current', String(n === i)); });
    };

    if (dotsBox) {
      slides.forEach(function (s, n) {
        var b = doc.createElement('button');
        b.type = 'button';
        b.setAttribute('aria-label', 'Go to slide ' + (n + 1));
        b.addEventListener('click', function () { go(n); });
        dotsBox.appendChild(b);
        dots.push(b);
      });
    }
    if (prev) prev.addEventListener('click', function () { go(index() - 1); });
    if (next) next.addEventListener('click', function () { go(index() + 1); });
    track.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowRight') { e.preventDefault(); go(index() + 1); }
      if (e.key === 'ArrowLeft') { e.preventDefault(); go(index() - 1); }
    });
    track.addEventListener('scroll', function () { window.requestAnimationFrame(update); }, { passive: true });
    window.addEventListener('resize', update);
    update();
  });

  /* ----- 소식 분류 필터 ----- */
  $$('[data-filter]').forEach(function (box) {
    var group = box.dataset.filter;
    var lists = $$('[data-filter-list="' + group + '"]');
    var sections = $$('[data-filter-section="' + group + '"]');
    var empty = $('[data-filter-empty="' + group + '"]');
    var buttons = $$('.filter-btn', box);

    var apply = function (value) {
      var shownTotal = 0;
      lists.forEach(function (list) {
        var limit = parseInt(list.dataset.limit || '0', 10);
        var shown = 0;
        $$('.news-item', list).forEach(function (item) {
          var ok = (!value || item.dataset.cat === value) && (!limit || shown < limit);
          item.hidden = !ok;
          if (ok) shown += 1;
        });
        shownTotal += shown;
        var sec = list.closest('[data-filter-section]');
        if (sec) sec.hidden = shown === 0;
        /* 접어 둔 구역: 개수를 고쳐 적고, 분류를 고르면 해당 소식이 보이도록 펼칩니다. '전체'로 돌아오면 다시 접습니다. */
        var fold = list.closest('[data-filter-fold]');
        if (fold) {
          var count = $('[data-fold-count]', fold);
          if (count) count.textContent = shown + (shown === 1 ? ' item' : ' items');
          if (value && shown > 0 && !fold.open) { fold.open = true; fold.dataset.autoOpened = '1'; }
          else if (!value && fold.dataset.autoOpened) { fold.open = false; delete fold.dataset.autoOpened; }
        }
      });
      if (empty) empty.hidden = shownTotal > 0;
      buttons.forEach(function (b) { b.setAttribute('aria-pressed', String(b.dataset.value === value)); });
    };
    buttons.forEach(function (b) {
      b.addEventListener('click', function () { apply(b.dataset.value); });
    });
    apply('');
    void sections;
  });

  /* ----- 논문 검색 ----- */
  var search = $('[data-pub-search]');
  if (search) {
    var pubs = $$('[data-pub]').map(function (el) { return { el: el, text: el.textContent.toLowerCase() }; });
    var status = $('[data-pub-status]');
    var emptyMsg = $('[data-pub-empty]');
    var total = pubs.length;
    var run = function () {
      var words = search.value.toLowerCase().split(/\s+/).filter(Boolean);
      var shown = 0;
      pubs.forEach(function (p) {
        var ok = words.every(function (w) { return p.text.indexOf(w) !== -1; });
        p.el.hidden = !ok;
        if (ok) shown += 1;
      });
      $$('[data-pub-group]').forEach(function (g) { g.hidden = !$('[data-pub]:not([hidden])', g); });
      $$('[data-pub-section]').forEach(function (s) {
        var n = $$('[data-pub]:not([hidden])', s).length;
        s.hidden = n === 0;
        var c = $('[data-count-for="' + s.id + '"]');
        if (c) c.textContent = n;
      });
      if (emptyMsg) emptyMsg.hidden = shown > 0;
      if (status) status.textContent = words.length ? shown + ' of ' + total + ' entries match' : '';
    };
    search.addEventListener('input', run);
  }

  /* ----- 영상: 누르면 그 자리에서 재생 ----- */
  doc.addEventListener('click', function (e) {
    var link = e.target.closest ? e.target.closest('a[data-embed]') : null;
    if (!link || preview) return;            // 미리보기 환경에서는 새 탭으로 열림
    var frame = link.closest('[data-video-frame]');
    if (!frame) return;
    e.preventDefault();
    var iframe = doc.createElement('iframe');
    iframe.src = link.dataset.embed;
    iframe.title = link.getAttribute('aria-label') || 'Video';
    iframe.allow = 'accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share';
    iframe.allowFullscreen = true;
    iframe.referrerPolicy = 'strict-origin-when-cross-origin';
    frame.classList.add('is-playing');
    if (frame.classList.contains('video-frame')) { frame.innerHTML = ''; }
    frame.appendChild(iframe);
  });

  /* ----- 지도 ----- */
  $$('[data-map]').forEach(function (box) {
    if (preview) return;
    var iframe = doc.createElement('iframe');
    iframe.src = box.dataset.map;
    iframe.title = 'Map';
    iframe.loading = 'lazy';
    iframe.referrerPolicy = 'no-referrer-when-downgrade';
    box.appendChild(iframe);
    if (box.parentElement) box.parentElement.classList.add('has-map');
  });

  /* ----- 사진 크게 보기 ----- */
  var box = $('#lightbox');
  var shots = $$('a[data-lightbox]');
  if (box && shots.length && typeof box.showModal === 'function') {
    var img = $('img', box);
    var cap = $('figcaption', box);
    var current = 0;
    var show = function (i) {
      current = (i + shots.length) % shots.length;
      var a = shots[current];
      img.src = a.getAttribute('href');
      img.alt = a.dataset.caption || '';
      cap.textContent = a.dataset.caption || '';
    };
    shots.forEach(function (a, i) {
      a.addEventListener('click', function (e) {
        e.preventDefault();
        show(i);
        box.showModal();
      });
    });
    $('[data-close]', box).addEventListener('click', function () { box.close(); });
    $('[data-prev]', box).addEventListener('click', function () { show(current - 1); });
    $('[data-next]', box).addEventListener('click', function () { show(current + 1); });
    box.addEventListener('click', function (e) { if (e.target === box) box.close(); });
    box.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowLeft') show(current - 1);
      if (e.key === 'ArrowRight') show(current + 1);
    });
    if (shots.length < 2) { $('[data-prev]', box).hidden = true; $('[data-next]', box).hidden = true; }
  }

  /* ----- 모집 안내: 한국어 / English 전환 ----- */
  $$('[data-tabs]').forEach(function (tabs) {
    var buttons = $$('[role="tab"]', tabs);
    var select = function (btn, focus) {
      buttons.forEach(function (b) {
        var on = b === btn;
        b.setAttribute('aria-selected', String(on));
        b.tabIndex = on ? 0 : -1;
        var panel = doc.getElementById(b.getAttribute('aria-controls'));
        if (panel) panel.hidden = !on;
      });
      if (focus) btn.focus();
    };
    buttons.forEach(function (b, i) {
      b.addEventListener('click', function () { select(b, false); });
      b.addEventListener('keydown', function (e) {
        if (e.key === 'ArrowRight') select(buttons[(i + 1) % buttons.length], true);
        if (e.key === 'ArrowLeft') select(buttons[(i - 1 + buttons.length) % buttons.length], true);
      });
    });
    var english = (navigator.language || '').toLowerCase().indexOf('ko') !== 0;
    select(buttons[english && buttons[1] ? 1 : 0], false);
  });
})();

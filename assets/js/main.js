/* ============================================================
   CyberHawks — interactive enhancements
   Vanilla JS, no dependencies. All effects degrade gracefully
   and respect prefers-reduced-motion.
   ============================================================ */
(function () {
  'use strict';

  var reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* ---------- sticky header + scroll progress bar ---------- */
  var header = document.querySelector('header');
  var progressBar = document.querySelector('.progress-bar');
  var backToTop = document.querySelector('.back-to-top');

  function onScroll() {
    var y = window.scrollY;
    if (header) header.classList.toggle('scrolled', y > 12);
    if (backToTop) backToTop.classList.toggle('visible', y > 480);
    if (progressBar) {
      var max = document.documentElement.scrollHeight - window.innerHeight;
      progressBar.style.width = (max > 0 ? (y / max) * 100 : 0) + '%';
    }
  }
  window.addEventListener('scroll', onScroll, { passive: true });
  onScroll();

  if (backToTop) {
    backToTop.addEventListener('click', function () {
      window.scrollTo({ top: 0, behavior: reduceMotion ? 'auto' : 'smooth' });
    });
  }

  /* ---------- mobile navigation ---------- */
  var toggle = document.querySelector('.nav-toggle');
  if (toggle && header) {
    toggle.addEventListener('click', function () {
      var open = header.classList.toggle('menu-open');
      toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
    // close menu after tapping a link
    header.querySelectorAll('nav a').forEach(function (a) {
      a.addEventListener('click', function () {
        header.classList.remove('menu-open');
        toggle.setAttribute('aria-expanded', 'false');
      });
    });
  }

  /* ---------- active nav link highlight ---------- */
  var path = window.location.pathname.replace(/index\.html$/, '');
  document.querySelectorAll('header nav a').forEach(function (a) {
    var href = a.getAttribute('href') || '';
    if (!href || href.indexOf('#') !== -1) return;
    if (path === href || (href !== '/' && path.indexOf(href) === 0)) {
      a.classList.add('active');
    }
  });

  /* ---------- scroll reveal ---------- */
  var revealEls = document.querySelectorAll('.reveal');
  if ('IntersectionObserver' in window && !reduceMotion) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.add('revealed');
          io.unobserve(entry.target);
        }
      });
    }, { threshold: 0.12, rootMargin: '0px 0px -40px 0px' });
    revealEls.forEach(function (el) { io.observe(el); });
  } else {
    revealEls.forEach(function (el) { el.classList.add('revealed'); });
  }

  /* ---------- hero text decode effect ---------- */
  var decodeEl = document.querySelector('[data-decode]');
  if (decodeEl && !reduceMotion) {
    var finalText = decodeEl.textContent;
    var chars = '!<>-_\\/[]{}—=+*^?#01';
    var frame = 0;
    var queue = [];
    for (var i = 0; i < finalText.length; i++) {
      queue.push({
        from: finalText[i] === ' ' ? ' ' : chars[Math.floor(Math.random() * chars.length)],
        to: finalText[i],
        start: Math.floor(Math.random() * 20),
        end: Math.floor(Math.random() * 40) + 20
      });
    }
    (function decodeStep() {
      var out = '';
      var done = 0;
      for (var j = 0; j < queue.length; j++) {
        var q = queue[j];
        if (frame >= q.end) { done++; out += q.to; }
        else if (frame >= q.start) {
          if (!q.char || Math.random() < 0.28) {
            q.char = q.to === ' ' ? ' ' : chars[Math.floor(Math.random() * chars.length)];
          }
          out += q.char;
        } else { out += q.from; }
      }
      decodeEl.textContent = out;
      if (done < queue.length) { frame++; requestAnimationFrame(decodeStep); }
      else { decodeEl.textContent = finalText; }
    })();
  }

  /* ---------- hero terminal typing animation ---------- */
  var termEl = document.querySelector('[data-terminal]');
  if (termEl && !reduceMotion) {
    var command = termEl.getAttribute('data-terminal');
    var textEl = termEl.querySelector('.typed');
    var idx = 0;
    if (textEl) {
      (function typeChar() {
        if (idx <= command.length) {
          textEl.textContent = command.slice(0, idx);
          idx++;
          setTimeout(typeChar, 65 + Math.random() * 70);
        }
      })();
    }
  }

  /* ---------- animated stat counters ---------- */
  var counters = document.querySelectorAll('[data-count-to]');
  if (counters.length && 'IntersectionObserver' in window && !reduceMotion) {
    var co = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        var el = entry.target;
        var target = parseInt(el.getAttribute('data-count-to'), 10);
        var suffix = el.getAttribute('data-count-suffix') || '';
        var start = null;
        function tick(ts) {
          if (!start) start = ts;
          var t = Math.min((ts - start) / 1200, 1);
          var eased = 1 - Math.pow(1 - t, 3);
          el.textContent = Math.round(target * eased) + suffix;
          if (t < 1) requestAnimationFrame(tick);
        }
        requestAnimationFrame(tick);
        co.unobserve(el);
      });
    }, { threshold: 0.6 });
    counters.forEach(function (el) { co.observe(el); });
  } else {
    counters.forEach(function (el) {
      el.textContent = el.getAttribute('data-count-to') + (el.getAttribute('data-count-suffix') || '');
    });
  }

  /* ---------- matrix rain in hero ---------- */
  var canvas = document.getElementById('matrix-canvas');
  if (canvas && !reduceMotion) {
    var ctx = canvas.getContext('2d');
    var glyphs = '01ABCDEF<>{}$#@*+-=/\\|';
    var fontSize = 14;
    var columns = 0;
    var drops = [];
    var running = true;

    function resize() {
      canvas.width = canvas.offsetWidth;
      canvas.height = canvas.offsetHeight;
      columns = Math.floor(canvas.width / fontSize);
      drops = [];
      for (var c = 0; c < columns; c++) {
        drops[c] = Math.floor(Math.random() * -50);
      }
    }

    function draw() {
      if (!running) return;
      ctx.fillStyle = 'rgba(1, 26, 74, 0.18)';
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.font = fontSize + 'px JetBrains Mono, monospace';
      for (var c = 0; c < columns; c++) {
        var glyph = glyphs[Math.floor(Math.random() * glyphs.length)];
        ctx.fillStyle = Math.random() < 0.08 ? '#8fa7ff' : 'rgba(191, 201, 219, 0.75)';
        ctx.fillText(glyph, c * fontSize, drops[c] * fontSize);
        if (drops[c] * fontSize > canvas.height && Math.random() > 0.975) {
          drops[c] = 0;
        }
        drops[c]++;
      }
    }

    resize();
    var timer = setInterval(draw, 90);
    window.addEventListener('resize', resize);

    // pause when hero is off-screen or tab hidden
    if ('IntersectionObserver' in window) {
      new IntersectionObserver(function (entries) {
        entries.forEach(function (e) {
          if (e.isIntersecting && !running) { running = true; timer = setInterval(draw, 90); }
          else if (!e.isIntersecting && running) { running = false; clearInterval(timer); }
        });
      }).observe(canvas);
    }
    document.addEventListener('visibilitychange', function () {
      if (document.hidden && running) { running = false; clearInterval(timer); }
      else if (!document.hidden && !running) { running = true; timer = setInterval(draw, 90); }
    });
  }
})();
// ---------------------------------------------------------------
// Accordions (activities + meetings): native <details> tabs that
// enforce one-open-at-a-time. The <details> elements work even if
// this script never runs; JS just closes the siblings.
// ---------------------------------------------------------------
(function () {
  var items = document.querySelectorAll('details.acc-item');
  if (!items.length) return;
  items.forEach(function (item) {
    item.addEventListener('toggle', function () {
      if (!item.open) return;
      items.forEach(function (other) {
        if (other !== item && other.open) other.open = false;
      });
    });
  });
})();

// What a page of a game's HTML document expects of the console's browser, put before its own scripts by OfflinePage.java: window.nx (the footer's buttons, the system sounds).
// The footer is drawn under the page. The controller moves a focus over the page's links, or scrolls a page that has none. window.__pn is OfflinePage's side of it. How a page
// ends goes to OfflinePage as an address of END, but for one of http://localhost/, the page's own answer, which it takes as it is.
(function () {
  var END = 'https://end.peanuts.invalid/';
  var keys = {}, order = ['L', 'R', 'X', 'Y', 'B', 'A'], at = -1, bar = null;
  var none = function () {};
  function end(how) { location.href = END + how; }

  // ---- The focus over the page's links
  function links() {
    return Array.prototype.filter.call(document.querySelectorAll('a[href],button,[onclick]'), function (e) { return !e.closest('#__pnbar') && e.offsetParent !== null; });
  }
  function mark(n, scroll) {
    var l = links();
    if (!l.length) { at = -1; return; }
    at = Math.max(0, Math.min(n, l.length - 1));
    l.forEach(function (e, i) {
      var on = i === at, r = e.closest('section,li,tr');
      if (r && r.querySelectorAll('a[href],button').length === 1) {
        r.style.borderRadius = '10px'; r.style.background = on ? 'rgba(255,179,0,.20)' : ''; r.style.boxShadow = on ? 'inset 0 0 0 4px #ffb300' : '';
      } else { e.style.outline = on ? '5px solid #ffb300' : ''; e.style.outlineOffset = on ? '5px' : ''; }
      e.classList.toggle('focus', on);
    });
    l[at].focus({preventScroll: true});
    if (scroll) l[at].scrollIntoView({block: 'center'});
  }

  // ---- The footer: a button the page gave a job, else A on a page with links and B, back
  function key(k) {
    if (k in keys) { if (keys[k] && keys[k].fn) keys[k].fn(); return; }
    if (k === 'A') { var l = links(); if (at >= 0 && l[at]) l[at].click(); } else if (k === 'B') end('back');
  }
  function draw() {
    if (!bar) {
      bar = document.createElement('div'); bar.id = '__pnbar';
      bar.setAttribute('style', 'position:fixed;left:0;right:0;bottom:0;height:56px;line-height:56px;z-index:99999;background:rgba(20,20,20,.9);color:#fff;font:24px sans-serif;'
          + 'text-align:right;padding:0 28px;box-sizing:border-box');
      document.documentElement.appendChild(bar);
    }
    bar.textContent = '';
    order.forEach(function (k) {
      var a = k in keys ? keys[k] : k === 'A' && links().length ? {label: 'OK'} : k === 'B' ? {label: 'Back'} : null;
      if (!a) return;
      var s = document.createElement('span'), b = document.createElement('b');
      s.setAttribute('style', 'display:inline-block;margin-left:34px;line-height:56px;cursor:pointer');
      b.textContent = k;
      b.setAttribute('style', 'display:inline-block;min-width:34px;height:34px;line-height:34px;border-radius:17px;background:#fff;color:#141414;text-align:center;margin-right:10px;'
          + 'padding:0 6px;box-sizing:border-box');
      s.appendChild(b); s.appendChild(document.createTextNode(a.label || ''));
      s.addEventListener('click', function () { key(k); });
      bar.appendChild(s);
    });
  }

  window.nx = {
    footer: {
      setAssign: function (k, label, fn) { keys[k] = {label: label, fn: fn}; draw(); },
      unsetAssign: function (k) { keys[k] = null; draw(); },
      setFixed: none
    },
    playSystemSe: none, stopSystemSe: none, setCursorScrollSpeed: none, canHistoryBack: function () { return false; }, endApplet: function () { end('applet'); }
  };
  window.__pn = {
    key: key,
    move: function (d) { if (links().length) mark(at < 0 ? 0 : at + d, true); else window.scrollBy(0, d * 150); }
  };

  // the page ends where the footer starts, as on the console: also a page as high as the screen
  var style = document.createElement('style');
  style.textContent = 'html{box-sizing:border-box;padding-bottom:56px!important}';
  document.documentElement.appendChild(style);
  window.addEventListener('load', function () { mark(0, false); draw(); });
})();

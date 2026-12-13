/* Downloads page: checks the buyer's private key, then unlocks their songs. */
(function () {
  function $(id) { return document.getElementById(id); }
  var qs = new URLSearchParams(location.search);
  var stored = null;
  try { stored = localStorage.getItem('selah_dl_k'); } catch (e) {}
  var key = qs.get('k') || stored;

  function showGate(text) {
    $('dlLoading').hidden = true;
    $('dlOwned').hidden = true;
    $('dlGate').hidden = false;
    $('dlMsg').textContent = text || '';
  }

  function unlock(token, info, isNew) {
    var single = info.songs && info.songs.length ? info.songs : null;
    // Remember the key on this device, but never let a single-song key replace a collection key.
    try { if (!single || !localStorage.getItem('selah_dl_k')) localStorage.setItem('selah_dl_k', token); } catch (e) {}
    if (qs.get('k') !== token) history.replaceState(null, '', '?k=' + encodeURIComponent(token));
    var link = location.origin + '/downloads/?k=' + encodeURIComponent(token);
    var enc = encodeURIComponent(token);

    $('dlLoading').hidden = true;
    $('dlGate').hidden = true;
    $('dlOwned').hidden = false;
    $('dlInvoice').textContent = info.invoice;

    if (single) {
      // one song: show only its row, no album ZIPs or album list
      document.querySelector('.dl-toc').hidden = true;
      Array.prototype.forEach.call(document.querySelectorAll('.dl-group'), function (g) {
        var any = false;
        Array.prototype.forEach.call(g.querySelectorAll('.dl-row'), function (row) {
          var a = row.querySelector('[data-mp3]');
          var mine = a && single.indexOf(a.getAttribute('data-mp3')) >= 0;
          row.hidden = !mine;
          any = any || mine;
        });
        g.hidden = !any;
        var z = g.querySelector('[data-zip]');
        if (z) z.hidden = true;
        var sub = g.querySelector('.dlg-sub');
        if (sub) sub.hidden = true;
      });
    } else {
      Array.prototype.forEach.call(document.querySelectorAll('.dl-group, .dl-toc .chip'), function (el) {
        el.hidden = info.testaments.indexOf(el.getAttribute('data-t')) < 0;
      });
    }
    Array.prototype.forEach.call(document.querySelectorAll('[data-mp3]'), function (a) {
      a.href = '/dl/mp3/' + a.getAttribute('data-mp3') + '?k=' + enc;
      a.setAttribute('download', '');
    });
    Array.prototype.forEach.call(document.querySelectorAll('[data-zip]'), function (a) {
      a.href = '/dl/zip/' + a.getAttribute('data-zip') + '?k=' + enc;
    });
    // The Book of Lyrics: on its own, or included with the Complete Collection
    var book = $('dlBook');
    var bookOnly = !!info.book && !single && !info.testaments.length;
    if (book) {
      book.hidden = !info.book;
      Array.prototype.forEach.call(book.querySelectorAll('[data-book]'), function (a) {
        a.href = '/dl/book/' + a.getAttribute('data-book') + '?k=' + enc;
      });
      var inc = $('dlBookInc');
      if (inc) inc.hidden = bookOnly;
    }
    if (bookOnly) document.querySelector('.dl-toc').hidden = true;
    // The music license goes with the songs; a Book-of-Lyrics-only order gets the book notice instead.
    [['license', bookOnly], ['dlLicLine', bookOnly], ['dlTermsMusic', bookOnly],
     ['dlTermsBook', !bookOnly], ['dlTermsBookNote', !info.book]].forEach(function (p) {
      var el = $(p[0]);
      if (el) el.hidden = p[1];
    });

    $('dlMail').href = 'mailto:?subject=' + encodeURIComponent('My Selah Sound Collective downloads') +
      '&body=' + encodeURIComponent('My private download link (' + info.productName + ', order ' + info.invoice + '):\n\n' + link + '\n');
    $('dlCopy').onclick = function () {
      var label = $('dlCopy').querySelector('span');
      var done = function () { label.textContent = 'Link copied'; };
      if (navigator.clipboard) navigator.clipboard.writeText(link).then(done, function () { window.prompt('Copy your link:', link); });
      else window.prompt('Copy your link:', link);
    };

    if (isNew && single) {
      var ts = $('dlThanks');
      ts.textContent = 'Thank you! Your download should start in a moment. If it doesn’t, use the MP3 button below.';
      ts.hidden = false;
      setTimeout(function () { location.href = '/dl/mp3/' + single[0] + '?k=' + enc; }, 900);
    } else if (isNew && bookOnly) {
      var tb = $('dlThanks');
      tb.textContent = 'Thank you! Your Book of Lyrics is ready below, as a PDF and as an EPUB. Your purchase supports God’s Work and helps send kids to camp.';
      tb.hidden = false;
    } else if (isNew) {
      var t = $('dlThanks');
      t.textContent = info.physical
        ? 'Thank you! Your ' + (info.formatName || 'copy') + ' will be prepared and mailed to the address you gave PayPal. In the meantime, every song' + (info.book ? ' and The Book of Lyrics are' : ' is') + ' ready to download below.'
        : 'Thank you! Your songs' + (info.book ? ' and The Book of Lyrics' : '') + ' are ready below. Your purchase supports God’s Work and helps send kids to camp.';
      t.hidden = false;
    }
  }

  function check(token, isNew) {
    $('dlLoading').hidden = false;
    fetch('/api/access?k=' + encodeURIComponent(token))
      .then(function (r) {
        return r.json().catch(function () { return {}; }).then(function (d) {
          if (r.ok && d.testaments) return unlock(token, d, isNew);
          try { if (localStorage.getItem('selah_dl_k') === token) localStorage.removeItem('selah_dl_k'); } catch (e) {}
          showGate(qs.get('k') ? 'That download link is not valid. You can find your order below.' : '');
        });
      })
      .catch(function () { showGate('We could not check your link just now. Please refresh in a moment.'); });
  }

  $('dlFind').addEventListener('submit', function (e) {
    e.preventDefault();
    var f = e.target;
    $('dlMsg').textContent = 'Looking up your order…';
    fetch('/api/recover', {
      method: 'POST', headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ email: f.email.value, invoice: f.invoice.value })
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (d) {
        if (r.ok && d.token) check(d.token, false);
        else $('dlMsg').textContent = d.error || 'We could not find that order.';
      });
    }).catch(function () { $('dlMsg').textContent = 'Something went wrong. Please try again.'; });
  });

  if (key) check(key, qs.get('new') === '1');
  else showGate('');
})();

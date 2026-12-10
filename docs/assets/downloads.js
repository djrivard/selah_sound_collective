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
    try { localStorage.setItem('selah_dl_k', token); } catch (e) {}
    if (qs.get('k') !== token) history.replaceState(null, '', '?k=' + encodeURIComponent(token));
    var link = location.origin + '/downloads/?k=' + encodeURIComponent(token);
    var enc = encodeURIComponent(token);

    $('dlLoading').hidden = true;
    $('dlGate').hidden = true;
    $('dlOwned').hidden = false;
    $('dlInvoice').textContent = info.invoice;

    Array.prototype.forEach.call(document.querySelectorAll('.dl-group, .dl-toc .chip'), function (el) {
      el.hidden = info.testaments.indexOf(el.getAttribute('data-t')) < 0;
    });
    Array.prototype.forEach.call(document.querySelectorAll('[data-mp3]'), function (a) {
      a.href = '/dl/mp3/' + a.getAttribute('data-mp3') + '?k=' + enc;
      a.setAttribute('download', '');
    });
    Array.prototype.forEach.call(document.querySelectorAll('[data-zip]'), function (a) {
      a.href = '/dl/zip/' + a.getAttribute('data-zip') + '?k=' + enc;
    });

    $('dlMail').href = 'mailto:?subject=' + encodeURIComponent('My Selah Sound Collective downloads') +
      '&body=' + encodeURIComponent('My private download link (' + info.productName + ', order ' + info.invoice + '):\n\n' + link + '\n');
    $('dlCopy').onclick = function () {
      var label = $('dlCopy').querySelector('span');
      var done = function () { label.textContent = 'Link copied'; };
      if (navigator.clipboard) navigator.clipboard.writeText(link).then(done, function () { window.prompt('Copy your link:', link); });
      else window.prompt('Copy your link:', link);
    };

    if (isNew) {
      var t = $('dlThanks');
      t.textContent = info.physical
        ? 'Thank you! Your ' + (info.formatName || 'copy') + ' will be prepared and mailed to the address you gave PayPal. In the meantime, every song is ready to download below.'
        : 'Thank you! Your songs are ready below. Your purchase supports God’s Work and helps send kids to camp.';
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

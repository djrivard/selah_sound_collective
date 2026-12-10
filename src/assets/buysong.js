/* Song page: "Download the song" — buy one song through PayPal. Price is set on the server. */
(function () {
  var root = document.getElementById('buySong');
  if (!root) return;
  var cfg;
  try { cfg = JSON.parse(root.getAttribute('data-buy')); } catch (e) { return; }
  var btn = document.getElementById('buyBtn');
  var panel = document.getElementById('buyPanel');
  var pp = document.getElementById('buyPP');
  var msg = document.getElementById('buyMsg');
  var started = false;

  function say(text, isErr) { msg.textContent = text || ''; msg.classList.toggle('is-err', !!isErr); }
  function post(url, body) {
    return fetch(url, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) })
      .then(function (r) { return r.json().catch(function () { return {}; }).then(function (d) { d._ok = r.ok; return d; }); });
  }
  function loadSdk() {
    if (window.paypal && window.paypal.Buttons) return Promise.resolve(window.paypal);
    return new Promise(function (resolve, reject) {
      var s = document.createElement('script');
      s.src = 'https://www.paypal.com/sdk/js?client-id=' + encodeURIComponent(cfg.clientId) +
              '&currency=' + encodeURIComponent(cfg.currency) + '&intent=capture&components=buttons';
      s.onload = function () { resolve(window.paypal); };
      s.onerror = reject;
      document.head.appendChild(s);
    });
  }

  function start() {
    started = true;
    pp.innerHTML = '<p class="sco-wait">Loading secure checkout&hellip;</p>';
    loadSdk().then(function (paypal) {
      pp.innerHTML = '';
      return paypal.Buttons({
        style: { layout: 'vertical', color: 'gold', shape: 'pill', label: 'pay', height: 42 },
        createOrder: function () {
          say('');
          return post('/api/order', { product: 'song', format: cfg.slug }).then(function (d) {
            if (!d._ok || !d.id) throw new Error(d.error || 'Could not start the checkout.');
            return d.id;
          });
        },
        onApprove: function (data, actions) {
          say('Finishing your order…');
          return post('/api/capture', { orderID: data.orderID }).then(function (d) {
            if (d._ok && d.token) {
              location.href = '/downloads/?k=' + encodeURIComponent(d.token) + '&new=1';
              return;
            }
            if (d.reason === 'declined') return actions.restart();
            say(d.error || 'Something went wrong. You have not been charged.', true);
          });
        },
        onCancel: function () { say('Checkout closed. Nothing was charged.'); },
        onError: function (err) {
          var m = err && err.message;
          say(m && m.length < 200 && !/^[A-Z_]+$/.test(m) ? m : 'PayPal ran into a problem. Please try again in a moment.', true);
        }
      }).render(pp);
    }).catch(function () {
      started = false;
      pp.innerHTML = '';
      say('PayPal could not load. Please refresh the page and try again.', true);
    });
  }

  btn.addEventListener('click', function () {
    var open = panel.hidden;
    panel.hidden = !open;
    btn.setAttribute('aria-expanded', open ? 'true' : 'false');
    if (open && !started) start();
  });
})();

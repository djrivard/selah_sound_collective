/* Support page: "Own the Music" checkout (PayPal). Prices are set on the server. */
(function () {
  var root = document.getElementById('own');
  if (!root) return;
  var cfg;
  try { cfg = JSON.parse(root.getAttribute('data-shop')); } catch (e) { return; }

  var cards = root.querySelectorAll('.shop-card');
  var box = document.getElementById('shopCheckout');
  var nameEl = document.getElementById('scoName');
  var totalEl = document.getElementById('scoTotal');
  var opts = document.getElementById('scoOpts');
  var msg = document.getElementById('scoMsg');
  var pp = document.getElementById('ppButtons');
  var product = null, sdk = null, buttons = null;

  function choice(name) {
    var el = root.querySelector('input[name="' + name + '"]:checked');
    return el ? el.value : null;
  }
  function dollars(n) { return '$' + (n % 1 ? n.toFixed(2) : n); }
  function showTotal() {
    var p = cfg.products[product];
    if (p.physical) {
      var s = cfg.shipping[choice('ship')];
      totalEl.textContent = dollars(p.price) + ' + ' + dollars(s) + ' shipping = ' + dollars(p.price + s) + ' ' + cfg.currency;
    } else {
      totalEl.textContent = dollars(p.price) + ' ' + cfg.currency;
    }
  }
  function say(text, isErr) {
    msg.textContent = text || '';
    msg.classList.toggle('is-err', !!isErr);
  }
  function post(url, body) {
    return fetch(url, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) })
      .then(function (r) { return r.json().catch(function () { return {}; }).then(function (d) { d._ok = r.ok; return d; }); });
  }
  function loadSdk() {
    if (sdk) return sdk;
    sdk = new Promise(function (resolve, reject) {
      var s = document.createElement('script');
      s.src = 'https://www.paypal.com/sdk/js?client-id=' + encodeURIComponent(cfg.clientId) +
              '&currency=' + encodeURIComponent(cfg.currency) + '&intent=capture&components=buttons';
      s.onload = function () { resolve(window.paypal); };
      s.onerror = function () { sdk = null; reject(new Error('sdk')); };
      document.head.appendChild(s);
    });
    return sdk;
  }

  function render() {
    var chosen = product, p = cfg.products[chosen];
    nameEl.textContent = p.name;
    opts.hidden = !p.physical;
    showTotal();
    say('');
    if (buttons && buttons.close) { try { buttons.close(); } catch (e) {} }
    buttons = null;
    pp.innerHTML = '<p class="sco-wait">Loading secure checkout&hellip;</p>';
    loadSdk().then(function (paypal) {
      if (chosen !== product) return;            // the buyer picked something else meanwhile
      var conf = {
        style: { layout: 'vertical', color: 'gold', shape: 'pill', label: 'pay', height: 45 },
        createOrder: function () {
          say('');
          return post('/api/order', { product: chosen, format: choice('fmt'), region: choice('ship') })
            .then(function (d) {
              if (!d._ok || !d.id) throw new Error(d.error || 'Could not start the checkout.');
              return d.id;
            });
        },
        onApprove: function (data, actions) {
          say('Finishing your order…');
          return post('/api/capture', { orderID: data.orderID }).then(function (d) {
            if (d._ok && d.token) {
              try { localStorage.setItem('selah_dl_k', d.token); } catch (e) {}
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
      };
      if (p.physical) {
        conf.onShippingAddressChange = function (data, actions) {
          var cc = ((data.shippingAddress && data.shippingAddress.countryCode) || '').toUpperCase();
          if ((cc === 'CA') !== (choice('ship') === 'ca')) {
            say(choice('ship') === 'ca'
              ? 'That address is outside Canada — choose “Outside Canada” shipping first.'
              : 'That address is in Canada — choose “Canada” shipping first.', true);
            return actions.reject(data.errors && data.errors.COUNTRY_ERROR);
          }
        };
      }
      pp.innerHTML = '';
      buttons = paypal.Buttons(conf);
      return buttons.render(pp);
    }).catch(function () {
      pp.innerHTML = '';
      say('PayPal could not load. Please refresh the page and try again.', true);
    });
  }

  Array.prototype.forEach.call(cards, function (card) {
    card.addEventListener('click', function () {
      Array.prototype.forEach.call(cards, function (c) { c.setAttribute('aria-pressed', c === card ? 'true' : 'false'); });
      product = card.getAttribute('data-product');
      box.hidden = false;
      render();
      setTimeout(function () { box.scrollIntoView({ behavior: 'smooth', block: 'nearest' }); }, 60);
    });
  });
  Array.prototype.forEach.call(root.querySelectorAll('input[name="ship"]'), function (i) {
    i.addEventListener('change', function () { if (product) { showTotal(); say(''); } });
  });
})();

// Mailpack engangskode: slå til og fra under Indstillinger
(function () {
  function post(action, body) {
    return fetch('?_task=settings&_action=plugin.' + action, {
      method: 'POST',
      headers: {'Content-Type': 'application/json', 'X-Roundcube-Request': rcmail.env.request_token},
      body: JSON.stringify(body || {})
    }).then(function (r) {
      return r.json().then(function (j) {
        if (!r.ok) throw new Error(j.error || 'fejl');
        return j;
      });
    });
  }

  document.addEventListener('DOMContentLoaded', function () {
    var code = document.getElementById('mp-totp-code');
    var start = document.getElementById('mp-totp-start');
    var enable = document.getElementById('mp-totp-enable');
    var disable = document.getElementById('mp-totp-disable');

    if (start) {
      start.addEventListener('click', function () {
        post('mp_totp_start').then(function (res) {
          var qr = qrcode(0, 'M');
          qr.addData(res.uri);
          qr.make();
          document.getElementById('mp-totp-qr').innerHTML = qr.createSvgTag({cellSize: 4, margin: 0, scalable: true});
          document.getElementById('mp-totp-secret').textContent = res.secret.replace(/(.{4})/g, '$1 ').trim();
          document.getElementById('mp-totp-setup').style.display = '';
          start.style.display = 'none';
        }).catch(function () { alert('Engangskode kunne ikke startes.'); });
      });
    }
    if (enable) {
      enable.addEventListener('click', function () {
        post('mp_totp_enable', {code: code.value}).then(function () {
          location.reload();
        }).catch(function (e) { alert(e.message); });
      });
    }
    if (disable) {
      disable.addEventListener('click', function () {
        post('mp_totp_disable', {code: code.value}).then(function () {
          location.reload();
        }).catch(function (e) { alert(e.message); });
      });
    }
  });
})();

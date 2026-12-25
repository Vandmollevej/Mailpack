// Mailpack passkey: knap på login-siden
(function () {
  if (!window.PublicKeyCredential) return;

  function toBuf(s) {
    s = s.replace(/-/g, '+').replace(/_/g, '/');
    while (s.length % 4) s += '=';
    var bin = atob(s), buf = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) buf[i] = bin.charCodeAt(i);
    return buf.buffer;
  }
  function toB64u(buf) {
    var b = new Uint8Array(buf), s = '';
    for (var i = 0; i < b.length; i++) s += String.fromCharCode(b[i]);
    return btoa(s).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  }
  function post(action, body) {
    return fetch('plugins/mp_passkey/login.php?a=' + action, {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(body || {})
    }).then(function (r) {
      return r.json().then(function (j) {
        if (!r.ok) throw new Error(j.error || 'fejl');
        return j;
      });
    });
  }

  document.addEventListener('DOMContentLoaded', function () {
    var form = document.getElementById('login-form');
    if (!form) return;
    var holder = form.querySelector('.formbuttons');
    if (!holder) return;
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'button';
    btn.textContent = 'Log ind med passkey';
    holder.appendChild(btn);

    btn.addEventListener('click', function () {
      var challengeId;
      post('options').then(function (res) {
        challengeId = res.id;
        var pk = res.options.publicKey;
        pk.challenge = toBuf(pk.challenge);
        return navigator.credentials.get({publicKey: pk});
      }).then(function (cred) {
        return post('verify', {
          id: challengeId,
          credentialId: cred.id,
          clientDataJSON: toB64u(cred.response.clientDataJSON),
          authenticatorData: toB64u(cred.response.authenticatorData),
          signature: toB64u(cred.response.signature)
        });
      }).then(function (res) {
        document.getElementById('rcmloginuser').value = res.email;
        document.getElementById('rcmloginpwd').value = 'mpticket:' + res.ticket;
        form.submit();
      }).catch(function () {
        alert('Passkey kunne ikke bruges. Brug adgangskode i stedet.');
      });
    });
  });
})();

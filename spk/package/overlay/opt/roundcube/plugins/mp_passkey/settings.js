// Mailpack passkey: tilføj og fjern passkeys under Indstillinger
(function () {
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
    var add = document.getElementById('mp-pk-add');
    if (add) {
      add.addEventListener('click', function () {
        if (!window.PublicKeyCredential) {
          alert('Denne browser understøtter ikke passkeys.');
          return;
        }
        post('mp_passkey_options').then(function (opts) {
          var pk = opts.publicKey;
          pk.challenge = toBuf(pk.challenge);
          pk.user.id = toBuf(pk.user.id);
          (pk.excludeCredentials || []).forEach(function (c) { c.id = toBuf(c.id); });
          return navigator.credentials.create({publicKey: pk});
        }).then(function (cred) {
          return post('mp_passkey_register', {
            name: document.getElementById('mp-pk-name').value,
            clientDataJSON: toB64u(cred.response.clientDataJSON),
            attestationObject: toB64u(cred.response.attestationObject)
          });
        }).then(function () {
          location.reload();
        }).catch(function () {
          alert('Passkey kunne ikke oprettes.');
        });
      });
    }
    document.querySelectorAll('.mp-pk-del').forEach(function (b) {
      b.addEventListener('click', function () {
        if (!confirm('Fjerne denne passkey?')) return;
        post('mp_passkey_delete', {id: b.getAttribute('data-id')}).then(function () { location.reload(); });
      });
    });
  });
})();

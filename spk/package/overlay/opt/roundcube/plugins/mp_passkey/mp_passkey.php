<?php

/**
 * Mailpack passkey: log ind med FaceID, Touch ID eller en anden passkey i stedet for adgangskode.
 *
 * Login: login.php tjekker passkey'en og giver en engangsbillet. Login-formularen sender billetten
 * som adgangskode ("mpticket:..."), tillægget tjekker den her, og forbindelsen til Dovecot og Postfix
 * sker derefter med Mailpacks interne hovednøgle (kun gyldig fra denne maskine).
 */
class mp_passkey extends rcube_plugin
{
    public $task = '.*';
    public $noframe = true;
    public $noajax = true;

    private $rc;

    public function init()
    {
        $this->rc = rcmail::get_instance();
        $this->add_hook('authenticate', [$this, 'authenticate']);
        $this->add_hook('storage_connect', [$this, 'storage_connect']);
        $this->add_hook('smtp_connect', [$this, 'smtp_connect']);

        if ($this->rc->task == 'login') {
            $this->include_script('login.js');
        }

        if ($this->rc->task == 'settings') {
            $this->add_texts('localization/');
            $this->add_hook('settings_actions', [$this, 'settings_actions']);
            $this->register_action('plugin.mp_passkey', [$this, 'page']);
            $this->register_action('plugin.mp_passkey_options', [$this, 'reg_options']);
            $this->register_action('plugin.mp_passkey_register', [$this, 'reg_finish']);
            $this->register_action('plugin.mp_passkey_delete', [$this, 'reg_delete']);
        }
    }

    private function store()
    {
        require_once __DIR__ . '/store.php';
        return mp_passkey_store::db();
    }

    // ---- Login ----

    public function authenticate($args)
    {
        unset($_SESSION['mp_pk']);
        $pass = (string) $args['pass'];
        if (strpos($pass, 'mpticket:') === 0) {
            $db = $this->store();
            $st = $db->prepare('SELECT email FROM passkey_tickets WHERE ticket=? AND expires>=?');
            $st->execute([substr($pass, 9), time()]);
            $email = $st->fetchColumn();
            $db->prepare('DELETE FROM passkey_tickets WHERE ticket=?')->execute([substr($pass, 9)]);
            if ($email && strtolower($email) === strtolower(trim($args['user']))) {
                $_SESSION['mp_pk'] = strtolower($email);
                $args['pass'] = bin2hex(random_bytes(16));
            } else {
                $args['abort'] = true;
            }
        }
        return $args;
    }

    public function storage_connect($args)
    {
        if (!empty($_SESSION['mp_pk']) && strtolower($args['user']) === $_SESSION['mp_pk']) {
            require_once __DIR__ . '/store.php';
            $args['user'] = $args['user'] . '*mpmaster';
            $args['pass'] = mp_passkey_store::master_secret();
        }
        return $args;
    }

    public function smtp_connect($args)
    {
        if (!empty($_SESSION['mp_pk'])) {
            require_once __DIR__ . '/store.php';
            $args['smtp_user'] = '%u*mpmaster';
            $args['smtp_pass'] = mp_passkey_store::master_secret();
        }
        return $args;
    }

    // ---- Indstillinger: tilføj og fjern passkeys ----

    public function settings_actions($args)
    {
        $args['actions'][] = [
            'action' => 'plugin.mp_passkey',
            'class'  => 'password',
            'label'  => 'mp_passkey',
            'title'  => 'mp_passkey_title',
            'domain' => 'mp_passkey',
        ];
        return $args;
    }

    public function page()
    {
        $this->register_handler('plugin.body', [$this, 'body']);
        $this->rc->output->set_pagetitle($this->gettext('mp_passkey_title'));
        $this->include_script('settings.js');
        $this->rc->output->send('plugin');
    }

    public function body()
    {
        $st = $this->store()->prepare('SELECT id, name, created, last_used FROM passkeys WHERE email=? ORDER BY created');
        $st->execute([strtolower($this->rc->get_user_name())]);
        $rows = '';
        foreach ($st->fetchAll(PDO::FETCH_ASSOC) as $r) {
            $rows .= html::tag('tr', null,
                html::tag('td', null, rcube::Q($r['name'])) .
                html::tag('td', null, date('d-m-Y', $r['created'])) .
                html::tag('td', null, $r['last_used'] ? date('d-m-Y', $r['last_used']) : '-') .
                html::tag('td', null, html::tag('button', ['type' => 'button', 'class' => 'button mp-pk-del', 'data-id' => $r['id']], $this->gettext('mp_passkey_remove'))));
        }
        $list = $rows
            ? html::tag('table', ['class' => 'records-table'],
                html::tag('thead', null, html::tag('tr', null,
                    html::tag('th', null, $this->gettext('mp_passkey_name')) .
                    html::tag('th', null, $this->gettext('mp_passkey_created')) .
                    html::tag('th', null, $this->gettext('mp_passkey_used')) . html::tag('th'))) .
                html::tag('tbody', null, $rows))
            : html::p(null, $this->gettext('mp_passkey_none'));
        $form = html::p(null, html::tag('input', ['type' => 'text', 'id' => 'mp-pk-name', 'class' => 'form-control', 'maxlength' => 40, 'placeholder' => $this->gettext('mp_passkey_name')])) .
            html::p(['class' => 'formbuttons'], html::tag('button', ['type' => 'button', 'id' => 'mp-pk-add', 'class' => 'button mainaction'], $this->gettext('mp_passkey_add')));
        return html::div(['class' => 'box formcontent'], html::div(['class' => 'boxcontent'],
            html::p(null, $this->gettext('mp_passkey_info')) . $list . $form));
    }

    private function json($data, $code = 200)
    {
        http_response_code($code);
        header('Content-Type: application/json; charset=utf-8');
        echo json_encode($data);
        exit;
    }

    public function reg_options()
    {
        require_once __DIR__ . '/store.php';
        $email = strtolower($this->rc->get_user_name());
        $st = $this->store()->prepare('SELECT id FROM passkeys WHERE email=?');
        $st->execute([$email]);
        $exclude = array_map('mp_passkey_store::b64u_decode', $st->fetchAll(PDO::FETCH_COLUMN));
        $wa = mp_passkey_store::webauthn();
        $args = $wa->getCreateArgs($email, $email, $email, 60, true, true, null, $exclude);
        $_SESSION['mp_pk_challenge'] = base64_encode($wa->getChallenge()->getBinaryString());
        $this->json($args);
    }

    public function reg_finish()
    {
        require_once __DIR__ . '/store.php';
        try {
            $in = json_decode(file_get_contents('php://input'), true) ?: [];
            $wa = mp_passkey_store::webauthn();
            $data = $wa->processCreate(
                mp_passkey_store::b64u_decode($in['clientDataJSON'] ?? ''),
                mp_passkey_store::b64u_decode($in['attestationObject'] ?? ''),
                new \lbuchs\WebAuthn\Binary\ByteBuffer(base64_decode($_SESSION['mp_pk_challenge'] ?? '')),
                true, true, false, false
            );
            unset($_SESSION['mp_pk_challenge']);
            $name = trim((string) ($in['name'] ?? '')) ?: 'Passkey';
            $this->store()->prepare('INSERT INTO passkeys(id,email,name,public_key,sign_count,created) VALUES(?,?,?,?,?,?)')
                ->execute([
                    rtrim(strtr(base64_encode($data->credentialId), '+/', '-_'), '='),
                    strtolower($this->rc->get_user_name()),
                    mb_substr($name, 0, 40),
                    $data->credentialPublicKey,
                    (int) $wa->getSignatureCounter(),
                    time(),
                ]);
            $this->json(['ok' => true]);
        } catch (Throwable $e) {
            $this->json(['error' => 'Passkey kunne ikke oprettes'], 400);
        }
    }

    public function reg_delete()
    {
        $in = json_decode(file_get_contents('php://input'), true) ?: [];
        $this->store()->prepare('DELETE FROM passkeys WHERE id=? AND email=?')
            ->execute([$in['id'] ?? '', strtolower($this->rc->get_user_name())]);
        $this->json(['ok' => true]);
    }
}

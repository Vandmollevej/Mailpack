<?php

/**
 * Mailpack engangskode (TOTP): ekstra kode fra en app (Google Authenticator, Microsoft Authenticator, 1Password …)
 * efter login med adgangskode. Login med passkey springer koden over, fordi en passkey allerede er to faktorer.
 */
class mp_totp extends rcube_plugin
{
    public $task = '.*';
    public $noframe = true;
    public $noajax = true;

    private $rc;

    public function init()
    {
        $this->rc = rcmail::get_instance();
        $this->add_hook('startup', [$this, 'startup']);
        $this->add_hook('login_after', [$this, 'login_after']);

        if ($this->rc->task == 'settings') {
            $this->add_texts('localization/');
            $this->add_hook('settings_actions', [$this, 'settings_actions']);
            $this->register_action('plugin.mp_totp_verify', [$this, 'verify']);
            $this->register_action('plugin.mp_totp', [$this, 'page']);
            $this->register_action('plugin.mp_totp_start', [$this, 'start']);
            $this->register_action('plugin.mp_totp_enable', [$this, 'enable']);
            $this->register_action('plugin.mp_totp_disable', [$this, 'disable']);
        }
    }

    private $pdo;

    private function db()
    {
        if ($this->pdo) {
            return $this->pdo;
        }
        $db = new PDO('sqlite:' . getenv('MP_DB'));
        $db->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
        $db->setAttribute(PDO::ATTR_TIMEOUT, 5);
        $db->exec('CREATE TABLE IF NOT EXISTS totp(email TEXT PRIMARY KEY, secret TEXT NOT NULL, enabled INTEGER NOT NULL DEFAULT 0, last_step INTEGER NOT NULL DEFAULT 0, created INTEGER)');
        $db->exec('CREATE TABLE IF NOT EXISTS totp_fail(email TEXT NOT NULL, ts INTEGER NOT NULL)');
        $db->exec('DELETE FROM totp_fail WHERE ts < ' . (time() - 300));
        return $this->pdo = $db;
    }

    private function email()
    {
        return strtolower((string) $this->rc->get_user_name());
    }

    private function enabled_row($email)
    {
        $st = $this->db()->prepare('SELECT secret, last_step FROM totp WHERE email=? AND enabled=1');
        $st->execute([$email]);
        $row = $st->fetch(PDO::FETCH_ASSOC);
        $st->closeCursor();
        return $row;
    }

    // ---- Kode-udregning (RFC 6238, 6 cifre, 30 sekunder) ----

    private static function b32_encode($bin)
    {
        $alpha = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567';
        $bits = '';
        foreach (str_split($bin) as $c) {
            $bits .= str_pad(decbin(ord($c)), 8, '0', STR_PAD_LEFT);
        }
        $out = '';
        foreach (str_split($bits, 5) as $chunk) {
            $out .= $alpha[bindec(str_pad($chunk, 5, '0'))];
        }
        return $out;
    }

    private static function b32_decode($s)
    {
        $alpha = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567';
        $bits = '';
        foreach (str_split(strtoupper(preg_replace('/[^A-Za-z2-7]/', '', $s))) as $c) {
            $bits .= str_pad(decbin(strpos($alpha, $c)), 5, '0', STR_PAD_LEFT);
        }
        $out = '';
        foreach (str_split($bits, 8) as $byte) {
            if (strlen($byte) == 8) {
                $out .= chr(bindec($byte));
            }
        }
        return $out;
    }

    private static function code_at($secret, $step)
    {
        $hash = hash_hmac('sha1', pack('J', $step), self::b32_decode($secret), true);
        $o = ord($hash[19]) & 0xf;
        $n = ((ord($hash[$o]) & 0x7f) << 24) | (ord($hash[$o + 1]) << 16) | (ord($hash[$o + 2]) << 8) | ord($hash[$o + 3]);
        return str_pad((string) ($n % 1000000), 6, '0', STR_PAD_LEFT);
    }

    /** Giver tidsintervallet koden passer til, eller null. Intervaller på og før $last_step afvises (genbrug). */
    private static function match($secret, $code, $last_step)
    {
        $code = preg_replace('/\s+/', '', (string) $code);
        $now = intdiv(time(), 30);
        for ($d = -1; $d <= 1; $d++) {
            $step = $now + $d;
            if ($step > $last_step && hash_equals(self::code_at($secret, $step), $code)) {
                return $step;
            }
        }
        return null;
    }

    // ---- Login ----

    public function login_after($args)
    {
        $this->rc->session->remove('mp_totp_pending');
        if (empty($_SESSION['mp_pk']) && $this->enabled_row($this->email())) {
            $_SESSION['mp_totp_pending'] = 1;
        }
        return $args;
    }

    public function startup($args)
    {
        if (!empty($_SESSION['mp_totp_pending']) && !empty($_SESSION['user_id'])) {
            $allowed = $args['task'] == 'logout'
                || ($args['task'] == 'settings' && $args['action'] == 'plugin.mp_totp_verify');
            if (!$allowed) {
                header('Location: ./?_task=settings&_action=plugin.mp_totp_verify');
                exit;
            }
        }
        return $args;
    }

    public function verify()
    {
        $rc = $this->rc;
        if (empty($_SESSION['mp_totp_pending'])) {
            header('Location: ./?_task=mail');
            exit;
        }
        $email = $this->email();
        $db = $this->db();
        $error = '';
        if ($_SERVER['REQUEST_METHOD'] === 'POST') {
            $st = $db->prepare('SELECT COUNT(*) FROM totp_fail WHERE email=?');
            $st->execute([$email]);
            $fails = (int) $st->fetchColumn();
            $st->closeCursor();
            if ($fails >= 5) {
                $rc->kill_session();
                $this->page_html($this->gettext('mp_totp_locked'), '', true);
            }
            $row = $this->enabled_row($email);
            $step = $row && $rc->check_request(rcube_utils::INPUT_POST)
                ? self::match($row['secret'], rcube_utils::get_input_string('_code', rcube_utils::INPUT_POST), (int) $row['last_step'])
                : null;
            if ($step !== null) {
                $db->prepare('UPDATE totp SET last_step=? WHERE email=?')->execute([$step, $email]);
                $db->prepare('DELETE FROM totp_fail WHERE email=?')->execute([$email]);
                $this->rc->session->remove('mp_totp_pending');
                header('Location: ./?_task=mail');
                exit;
            }
            $db->prepare('INSERT INTO totp_fail(email, ts) VALUES(?, ?)')->execute([$email, time()]);
            $error = $this->gettext('mp_totp_wrong');
        }
        $this->page_html($error, $rc->get_request_token(), false);
    }

    private function page_html($message, $token, $locked)
    {
        $e = function ($s) { return htmlspecialchars($s, ENT_QUOTES, 'UTF-8'); };
        $logout = './?_task=logout&_token=' . urlencode($this->rc->get_request_token());
        header('Content-Type: text/html; charset=utf-8');
        header('Cache-Control: no-store');
        echo '<!doctype html><html lang="da"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            . '<title>' . $e($this->gettext('mp_totp_title')) . '</title><style>'
            . 'body{margin:0;background:#F9F2E6;color:#62200C;font:16px system-ui,sans-serif;display:flex;justify-content:center;padding:48px 16px}'
            . 'main{background:#fff;border:1px solid #E0D0C0;border-radius:8px;padding:24px;width:100%;max-width:340px}'
            . 'h1{font-size:20px;margin:0 0 16px}input{box-sizing:border-box;width:100%;padding:10px;border:1px solid #E0D0C0;border-radius:6px;font-size:20px;letter-spacing:4px;text-align:center}'
            . 'button{margin-top:12px;width:100%;padding:10px;border:0;border-radius:6px;background:#0255C9;color:#fff;font-size:16px;cursor:pointer}'
            . 'a{color:#0255C9}p.err{color:#62200C;font-weight:600}</style></head><body><main><h1>' . $e($this->gettext('mp_totp_title')) . '</h1>';
        if ($locked) {
            echo '<p class="err">' . $e($message) . '</p><p><a href="./">' . $e($this->gettext('mp_totp_back')) . '</a></p>';
        } else {
            echo '<p>' . $e($this->gettext('mp_totp_prompt')) . '</p>';
            if ($message) {
                echo '<p class="err">' . $e($message) . '</p>';
            }
            echo '<form method="post" action="./?_task=settings&amp;_action=plugin.mp_totp_verify"><input type="hidden" name="_token" value="' . $e($token) . '">'
                . '<input name="_code" inputmode="numeric" autocomplete="one-time-code" maxlength="8" autofocus required>'
                . '<button>' . $e($this->gettext('mp_totp_verify')) . '</button></form>'
                . '<p><a href="' . $e($logout) . '">' . $e($this->gettext('mp_totp_logout')) . '</a></p>';
        }
        echo '</main></body></html>';
        exit;
    }

    // ---- Indstillinger: slå engangskode til og fra ----

    public function settings_actions($args)
    {
        $args['actions'][] = [
            'action' => 'plugin.mp_totp',
            'class'  => 'password',
            'label'  => 'mp_totp',
            'title'  => 'mp_totp_title',
            'domain' => 'mp_totp',
        ];
        return $args;
    }

    public function page()
    {
        $this->register_handler('plugin.body', [$this, 'body']);
        $this->rc->output->set_pagetitle($this->gettext('mp_totp_title'));
        $this->include_script('qrcode.js');
        $this->include_script('settings.js');
        $this->rc->output->send('plugin');
    }

    public function body()
    {
        $on = (bool) $this->enabled_row($this->email());
        $code = html::p(null, html::tag('input', ['type' => 'text', 'id' => 'mp-totp-code', 'class' => 'form-control', 'inputmode' => 'numeric', 'maxlength' => 8, 'autocomplete' => 'off', 'placeholder' => $this->gettext('mp_totp_code')]));
        if ($on) {
            $inner = html::p(null, $this->gettext('mp_totp_on')) . $code .
                html::p(['class' => 'formbuttons'], html::tag('button', ['type' => 'button', 'id' => 'mp-totp-disable', 'class' => 'button'], $this->gettext('mp_totp_disable')));
        } else {
            $inner = html::p(null, $this->gettext('mp_totp_info')) .
                html::p(['class' => 'formbuttons'], html::tag('button', ['type' => 'button', 'id' => 'mp-totp-start', 'class' => 'button mainaction'], $this->gettext('mp_totp_start'))) .
                html::div(['id' => 'mp-totp-setup', 'style' => 'display:none'],
                    html::p(null, $this->gettext('mp_totp_scan')) .
                    html::div(['id' => 'mp-totp-qr', 'style' => 'width:200px;height:200px']) .
                    html::p(null, $this->gettext('mp_totp_key') . ' ' . html::tag('code', ['id' => 'mp-totp-secret'], '')) .
                    html::p(null, $this->gettext('mp_totp_confirm')) . $code .
                    html::p(['class' => 'formbuttons'], html::tag('button', ['type' => 'button', 'id' => 'mp-totp-enable', 'class' => 'button mainaction'], $this->gettext('mp_totp_enable'))));
        }
        return html::div(['class' => 'box formcontent'], html::div(['class' => 'boxcontent'], $inner));
    }

    private function json($data, $code = 200)
    {
        http_response_code($code);
        header('Content-Type: application/json; charset=utf-8');
        echo json_encode($data);
        exit;
    }

    public function start()
    {
        $secret = self::b32_encode(random_bytes(20));
        $_SESSION['mp_totp_new'] = $secret;
        $email = $this->email();
        $uri = 'otpauth://totp/' . rawurlencode('Mailpack:' . $email) . '?secret=' . $secret . '&issuer=Mailpack&algorithm=SHA1&digits=6&period=30';
        $this->json(['secret' => $secret, 'uri' => $uri]);
    }

    public function enable()
    {
        $in = json_decode(file_get_contents('php://input'), true) ?: [];
        $secret = $_SESSION['mp_totp_new'] ?? '';
        $step = $secret ? self::match($secret, $in['code'] ?? '', 0) : null;
        if ($step === null) {
            $this->json(['error' => $this->gettext('mp_totp_wrong')], 400);
        }
        $this->db()->prepare('INSERT OR REPLACE INTO totp(email, secret, enabled, last_step, created) VALUES(?, ?, 1, ?, ?)')
            ->execute([$this->email(), $secret, $step, time()]);
        $this->rc->session->remove('mp_totp_new');
        $this->json(['ok' => true]);
    }

    public function disable()
    {
        $in = json_decode(file_get_contents('php://input'), true) ?: [];
        $email = $this->email();
        $row = $this->enabled_row($email);
        $step = $row ? self::match($row['secret'], $in['code'] ?? '', (int) $row['last_step']) : null;
        if ($step === null) {
            $this->json(['error' => $this->gettext('mp_totp_wrong')], 400);
        }
        $this->db()->prepare('DELETE FROM totp WHERE email=?')->execute([$email]);
        $this->json(['ok' => true]);
    }
}

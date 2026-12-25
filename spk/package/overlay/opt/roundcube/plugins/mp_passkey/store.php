<?php
// Mailpack passkey: fælles database- og WebAuthn-funktioner (bruges af tillægget og af login.php)

class mp_passkey_store
{
    public static function db()
    {
        $db = new PDO('sqlite:' . getenv('MP_DB'));
        $db->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
        $db->exec('CREATE TABLE IF NOT EXISTS passkeys(id TEXT PRIMARY KEY, email TEXT NOT NULL, name TEXT NOT NULL, public_key TEXT NOT NULL, sign_count INTEGER NOT NULL DEFAULT 0, created INTEGER NOT NULL, last_used INTEGER)');
        $db->exec('CREATE TABLE IF NOT EXISTS passkey_challenges(id TEXT PRIMARY KEY, challenge TEXT NOT NULL, expires INTEGER NOT NULL)');
        $db->exec('CREATE TABLE IF NOT EXISTS passkey_tickets(ticket TEXT PRIMARY KEY, email TEXT NOT NULL, expires INTEGER NOT NULL)');
        $db->exec('DELETE FROM passkey_challenges WHERE expires < ' . time());
        $db->exec('DELETE FROM passkey_tickets WHERE expires < ' . time());
        return $db;
    }

    public static function webauthn()
    {
        require_once __DIR__ . '/lib/src/WebAuthn.php';
        \lbuchs\WebAuthn\Binary\ByteBuffer::$useBase64UrlEncoding = true;
        $host = strtolower(preg_replace('/:\d+$/', '', $_SERVER['HTTP_HOST'] ?? ''));
        return new \lbuchs\WebAuthn\WebAuthn('Mailpack', $host, ['none'], true);
    }

    public static function b64u_decode($s)
    {
        return base64_decode(strtr((string) $s, '-_', '+/'));
    }

    public static function master_secret()
    {
        return trim((string) @file_get_contents(getenv('MP_MASTER_FILE')));
    }
}

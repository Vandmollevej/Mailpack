<?php
// Mailpack passkey: login uden adgangskode. Kaldes af login-siden før brugeren er logget ind.
//   POST ?a=options  -> henter en udfordring
//   POST ?a=verify   -> tjekker passkey'en og giver en engangsbillet, som login-formularen bruger
require __DIR__ . '/store.php';
use lbuchs\WebAuthn\Binary\ByteBuffer;

header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');

function mp_out($data, $code = 200)
{
    http_response_code($code);
    echo json_encode($data);
    exit;
}

if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    mp_out(['error' => 'POST kræves'], 405);
}

$in = json_decode(file_get_contents('php://input'), true) ?: [];
$a = $_GET['a'] ?? '';

try {
    $db = mp_passkey_store::db();
    $wa = mp_passkey_store::webauthn();

    if ($a === 'options') {
        $args = $wa->getGetArgs([], 60, true, true, true, true, true, true);
        $id = bin2hex(random_bytes(16));
        $db->prepare('INSERT INTO passkey_challenges VALUES(?,?,?)')
           ->execute([$id, base64_encode($wa->getChallenge()->getBinaryString()), time() + 120]);
        mp_out(['id' => $id, 'options' => $args]);
    }

    if ($a === 'verify') {
        $st = $db->prepare('SELECT challenge FROM passkey_challenges WHERE id=? AND expires>=?');
        $st->execute([$in['id'] ?? '', time()]);
        $ch = $st->fetchColumn();
        $db->prepare('DELETE FROM passkey_challenges WHERE id=?')->execute([$in['id'] ?? '']);
        if (!$ch) {
            throw new Exception('udløbet');
        }
        $st = $db->prepare('SELECT * FROM passkeys WHERE id=?');
        $st->execute([$in['credentialId'] ?? '']);
        $row = $st->fetch(PDO::FETCH_ASSOC);
        if (!$row) {
            throw new Exception('ukendt passkey');
        }
        $wa->processGet(
            mp_passkey_store::b64u_decode($in['clientDataJSON'] ?? ''),
            mp_passkey_store::b64u_decode($in['authenticatorData'] ?? ''),
            mp_passkey_store::b64u_decode($in['signature'] ?? ''),
            $row['public_key'],
            new ByteBuffer(base64_decode($ch)),
            (int) $row['sign_count'],
            true,
            true
        );
        $db->prepare('UPDATE passkeys SET sign_count=?, last_used=? WHERE id=?')
           ->execute([(int) $wa->getSignatureCounter(), time(), $row['id']]);
        $ticket = bin2hex(random_bytes(32));
        $db->prepare('INSERT INTO passkey_tickets VALUES(?,?,?)')->execute([$ticket, $row['email'], time() + 60]);
        mp_out(['ticket' => $ticket, 'email' => $row['email']]);
    }

    mp_out(['error' => 'ukendt handling'], 400);
} catch (Throwable $e) {
    sleep(1);
    mp_out(['error' => 'Passkey kunne ikke bruges'], 400);
}

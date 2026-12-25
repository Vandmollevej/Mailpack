<?php
// Mailpack: enkel webmail
$config['db_dsnw'] = 'sqlite:///@VAR@/data/roundcube.sqlite?mode=0640';
$config['imap_host'] = 'ssl://127.0.0.1:@PORT_IMAPS@';
$config['smtp_host'] = 'tls://127.0.0.1:@PORT_SUBMISSION@';
$config['imap_conn_options'] = ['ssl' => ['verify_peer' => false, 'verify_peer_name' => false]];
$config['smtp_conn_options'] = ['ssl' => ['verify_peer' => false, 'verify_peer_name' => false]];
$config['smtp_user'] = '%u';
$config['smtp_pass'] = '%p';
$config['product_name'] = 'Mail';
$config['display_product_info'] = 0;
$config['language'] = 'da_DK';
$config['skin'] = 'mailpack';
$config['skin_logo'] = ['mailpack:*' => 'skins/mailpack/images/mailpack-logo.png'];
$config['plugins'] = ['password', 'mp_passkey', 'mp_totp'];
$config['enable_installer'] = false;
$config['draft_autosave'] = 300;
$config['refresh_interval'] = 60;
$config['temp_dir'] = '@VAR@/tmp/roundcube';
$config['log_dir'] = '@LOG@/';
$config['des_key'] = '@DES_KEY@';
$config['max_message_size'] = '25M';

// Skift adgangskode (gemmes som hash i Mailpacks database)
$config['password_driver'] = 'sql';
$config['password_db_dsn'] = 'sqlite:///@DATA@/mailpack.sqlite';
$config['password_query'] = 'UPDATE users SET password = %P WHERE email = %u';
$config['password_algorithm'] = 'sha512-crypt';
$config['password_algorithm_prefix'] = '{SHA512-CRYPT}';
$config['password_confirm_current'] = true;
$config['password_minimum_length'] = 10;

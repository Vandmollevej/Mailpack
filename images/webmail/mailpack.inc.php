<?php
// Mailpack: enkel webmail
$config['product_name'] = 'Mail';
$config['imap_conn_options'] = ['ssl' => ['verify_peer' => false, 'verify_peer_name' => false]];
$config['smtp_conn_options'] = ['ssl' => ['verify_peer' => false, 'verify_peer_name' => false]];
$config['smtp_user'] = '%u';
$config['smtp_pass'] = '%p';
$config['language'] = 'da_DK';
$config['skin'] = 'elastic';
$config['plugins'] = ['password'];
$config['enable_installer'] = false;
$config['draft_autosave'] = 300;
$config['refresh_interval'] = 60;

// Skift adgangskode (gemmes som hash i Mailpacks database)
$config['password_driver'] = 'sql';
$config['password_db_dsn'] = 'sqlite:////data/db/mailpack.sqlite';
$config['password_query'] = 'UPDATE users SET password = %P WHERE email = %u';
$config['password_algorithm'] = 'sha512-crypt';
$config['password_algorithm_prefix'] = '{SHA512-CRYPT}';
$config['password_confirm_current'] = true;
$config['password_minimum_length'] = 10;

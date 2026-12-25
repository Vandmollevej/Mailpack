# Mailpack

A lean mail server package for Synology NAS (DSM 7): SMTP, IMAP, spam and virus filtering, search and webmail, installed as a native `.spk` package.

## What is in this repository

- `spk/` is the package: `INFO.in`, `conf/privilege`, install and start/stop scripts, the install wizard (`WIZARD_UIFILES/`), the DSM desktop entry (`ui/config`) and the files that end up in the package (`package/overlay/`).
- `spk/build/` builds the program tree in Docker (`Dockerfile`, `bundle.sh`) and generates the webmail skin from the Roundcube Elastic skin (`theme/make-skin.sh`).
- `spk/build-spk.sh` assembles the finished `.spk` from the built tree.
- `spk/root-task.sh` is a script for the DSM Task Scheduler (run as root) that copies the DSM certificate for your mail host to Mailpack, so renewals follow along.
- `images/` holds the Dockerfiles and configuration for the services (Postfix, Dovecot, Rspamd, ClamAV with a small scan gateway, Roundcube webmail and admin tools). `docker-compose.yml` is a container setup for the same services.
- `package/overlay/bin/` holds the admin site (`mp-admin.py`), the command line tool (`mp`) and a small HTTP API (`mpapi.py`) that only answers to approved IP addresses with a valid bearer token.

## Building

```sh
spk/build-spk.sh <built-program-tree> <output-dir> [version]
```

The program tree must be built with `PREFIX=/var/packages/Mailpack/target` (see `spk/build/Dockerfile`). The package is built for `x86_64` and DSM 7.0 or newer (`spk/package/spk/INFO.in`). Install the resulting `.spk` with **Package Center → Manual Install**.

## Configuration

There are no personal defaults in the code. Set these yourself:

- `MAILPACK_HOST` in `spk/root-task.sh`: the host name of your mail server (default `mail.example.com`). `MAILPACK_FALLBACK_SAN` is an optional pattern for a fallback certificate.
- `MAILPACK_ADMIN_EMAIL` at install time: the first user allowed to use the admin site. Otherwise add one afterwards with `mp admin add <email>`.
- Secrets for `docker-compose.yml` are read from an `.env` file that is **not** part of this repository (it is listed in `.gitignore`).

## Notes

- Comments and help texts in the code are mostly in Danish.
- This is a personal project shared as is. Issues and pull requests are welcome.

## License

MIT for the code in this repository, see [LICENSE](LICENSE). The package build pulls in third-party software (for example Postfix, Dovecot, Rspamd, ClamAV and Roundcube) that keeps its own license, and bundled libraries keep their own license headers. The webmail skin is generated from Roundcube's Elastic skin, which is licensed CC BY-SA.

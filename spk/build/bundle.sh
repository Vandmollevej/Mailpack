#!/bin/bash
# Samler programmer + biblioteker i /out/target (bliver til pakkens "target"-mappe).
# Alle binærfiler får RPATH, så de finder deres biblioteker i pakken og ikke i DSM.
set -uo pipefail
OUT=/out/target
rm -rf "$OUT"; mkdir -p "$OUT/lib"

pkgs="postfix postfix-sqlite postfix-pcre libsasl2-modules \
 clamav clamav-daemon clamav-freshclam clamav-base $(dpkg-query -W -f='${db:Status-Abbrev} ${Package}\n' 'libclamav*' 'libfreshclam*' 2>/dev/null | awk '$1 ~ /^ii/ {print $2}' || true) \
 php8.2-fpm php8.2-cli php8.2-common php8.2-sqlite3 php8.2-mbstring php8.2-intl php8.2-xml php8.2-curl php8.2-zip php8.2-opcache \
 nginx nginx-common"

# 1) kopier pakkernes filer (uden konfiguration og dokumentation)
for p in $pkgs; do
  dpkg -L "$p" 2>/dev/null | while read -r f; do
    [ -f "$f" ] || continue
    case "$f" in
      /usr/share/doc/*|/usr/share/man/*|/usr/share/lintian/*|/etc/*|/usr/share/locale/*) continue;;
    esac
    mkdir -p "$OUT$(dirname "$f")"
    cp -a "$f" "$OUT$f"
  done
done
# symlinks (fx /usr/sbin/postfix) skal også med
for p in $pkgs; do
  dpkg -L "$p" 2>/dev/null | while read -r f; do
    [ -L "$f" ] || continue
    mkdir -p "$OUT$(dirname "$f")"
    cp -a "$f" "$OUT$f"
  done
done

# Dovecot med Sieve og søgeindeks er bygget til PREFIX i Dockerfile; webmail ligger i /opt
cp -a "$PREFIX/." "$OUT/"
rm -rf "$OUT/include" "$OUT/share/doc" "$OUT/share/man"
mkdir -p "$OUT/opt" && cp -a /opt/roundcube "$OUT/opt/roundcube"
# standardopsætning, som programmerne selv forventer (ligger ellers kun i /etc)
mkdir -p "$OUT/etc/nginx"
cp -a /etc/nginx/mime.types /etc/nginx/fastcgi_params "$OUT/etc/nginx/"

cp /shim/mpshim.so "$OUT/lib/mpshim.so"

# Postfix' master nægter at køre uden root ("reserved for the superuser"). Pakken kører som
# en almindelig bruger, så den ene betingede hop (je -> jmp) efter getuid-kaldet ændres.
MASTER="$OUT/usr/lib/postfix/sbin/master"
perl -0777 -pi -e 's/(\xe8\x8a\xf8\xff\xff\x85\xc0)\x74\x0e(\x48\x8d\x3d\xef\x46\x00\x00)/$1\xeb\x0e$2/' "$MASTER"
if ! perl -0777 -ne 'exit(/\xe8\x8a\xf8\xff\xff\x85\xc0\xeb\x0e\x48\x8d\x3d\xef\x46\x00\x00/ ? 0 : 1)' "$MASTER"; then
  echo "FEJL: kunne ikke rette Postfix master (anden version?)"; exit 1
fi
echo "Postfix master rettet til at køre uden root"

# programmernes egne biblioteker (rspamd, clamav) skal ligge sammen med de øvrige
for d in usr/lib/rspamd usr/lib/x86_64-linux-gnu; do
  ls "$OUT/$d"/lib*.so* >/dev/null 2>&1 && cp -a "$OUT/$d"/lib*.so* "$OUT/lib/" || true
done

# 2) saml alle delte biblioteker, også glibc. DSM's glibc mangler funktioner, som Debians
#    programmer bruger (fx arc4random), så pakken har sin egen glibc og egen loader.
is_base() { case "$(basename "$1")" in
  linux-vdso*) return 0;; esac; return 1; }

collect() {
  ldd "$1" 2>/dev/null | awk '/=>/ {print $3}' | while read -r lib; do
    [ -f "$lib" ] || continue
    is_base "$lib" && continue
    [ -f "$OUT/lib/$(basename "$lib")" ] || cp -L "$lib" "$OUT/lib/"
  done
}
find "$OUT" -type f \( -perm -u+x -o -name '*.so*' \) | while read -r f; do
  file -b "$f" | grep -q '^ELF' && collect "$f"
done
# biblioteker kan selv trække andre biblioteker med
for i in 1 2 3; do
  for f in "$OUT"/lib/*.so*; do collect "$f"; done
done

# glibc's loader og NSS-moduler (til opslag af brugere i /etc/passwd)
cp -L /lib64/ld-linux-x86-64.so.2 "$OUT/lib/"
for m in /lib/x86_64-linux-gnu/libnss_files.so.2 /lib/x86_64-linux-gnu/libnss_dns.so.2 /lib/x86_64-linux-gnu/libresolv.so.2; do
  cp -L "$m" "$OUT/lib/"
done

# 3) RPATH relativt til hver fils placering, og egen loader med absolut sti
#    (TARGET_PREFIX er der, hvor pakken ender på DSM: /var/packages/Mailpack/target)
: "${TARGET_PREFIX:?sæt TARGET_PREFIX}"
find "$OUT" -type f | while read -r f; do
  file -b "$f" | grep -q '^ELF' || continue
  # glibc's egne filer må ikke ændres med patchelf (det ødelægger dem)
  case "$(basename "$f")" in
    ld-linux*|libc.so*|libm.so*|libdl.so*|libpthread.so*|librt.so*|libresolv.so*|libutil.so*|libnsl.so*|libnss_*|libcrypt.so*|libanl.so*) continue;;
  esac
  rel=$(realpath --relative-to="$(dirname "$f")" "$OUT/lib")
  patchelf --set-rpath "\$ORIGIN/$rel:\$ORIGIN/$rel/dovecot" "$f" 2>/dev/null || true
  if patchelf --print-interpreter "$f" >/dev/null 2>&1; then
    patchelf --set-interpreter "$TARGET_PREFIX/lib/ld-linux-x86-64.so.2" "$f"
  fi
done

# Postfix skifter bruger på flere steder (set_ugid/set_eugid) og forsøger at blive root først.
# Pakken kører som den rigtige bruger i forvejen, så de to funktioner gøres til tomme kald (ret).
patch_ret() { # bibliotek symbol
  local va off segoff segva segsz
  va=$(nm -D --defined-only "$1" | awk -v s="$2" '$3 == s {print $1}')
  if [ -z "$va" ]; then echo "FEJL: $2 ikke fundet i $1"; return 1; fi
  off=""
  while read -r segoff segva segsz; do
    if [ $((16#$va)) -ge $((segva)) ] && [ $((16#$va)) -lt $((segva + segsz)) ]; then
      off=$((segoff + 16#$va - segva)); break
    fi
  done < <(readelf -lW "$1" | awk '$1 == "LOAD" {print $2, $3, $5}')
  if [ -z "$off" ]; then echo "FEJL: filplacering for $2 ikke fundet"; return 1; fi
  printf '\xc3' | dd of="$1" bs=1 seek="$off" conv=notrunc 2>/dev/null
  echo "rettet $2 i $(basename "$1")"
}
for lib in $(find "$OUT" -name 'libpostfix-util.so*' -type f); do
  patch_ret "$lib" set_eugid
  patch_ret "$lib" set_ugid
done

du -sh "$OUT"
echo "--- vigtigste programmer"
ls "$OUT/usr/lib/postfix/sbin" | head -40 | tr '\n' ' '; echo
ls "$OUT/usr/lib/dovecot" | head -50 | tr '\n' ' '; echo

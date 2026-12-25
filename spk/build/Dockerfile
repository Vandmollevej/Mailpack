# Byggemiljø: Debian bookworm. Programmerne hentes/bygges her og samles til en mappe,
# der kører på DSM uden Docker. PREFIX er den sti, pakken får på DSM
# (/var/packages/Mailpack/target); Dovecot bygges med den som fast sti.
FROM debian:bookworm-slim
ENV DEBIAN_FRONTEND=noninteractive
ARG PREFIX=/var/packages/Mailpack/target
ARG DOVECOT_VERSION=2.3.21.1
ARG PIGEONHOLE_VERSION=0.5.21.1
ARG FLATCURVE_VERSION=1.0.5
ARG ROUNDCUBE_VERSION=1.6.11
ENV PREFIX=${PREFIX}

RUN echo "postfix postfix/main_mailer_type select No configuration" | debconf-set-selections \
 && apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl gnupg patchelf file binutils \
      build-essential autoconf automake libtool pkg-config bison flex \
      libssl-dev libsqlite3-dev libicu-dev libxapian-dev libbz2-dev zlib1g-dev libcap-dev liblzma-dev liblz4-dev libzstd-dev \
 && curl -fsSL https://rspamd.com/apt-stable/gpg.key | gpg --dearmor > /usr/share/keyrings/rspamd.gpg \
 && echo "deb [signed-by=/usr/share/keyrings/rspamd.gpg] https://rspamd.com/apt-stable/ bookworm main" > /etc/apt/sources.list.d/rspamd.list \
 && apt-get update \
 && apt-get install -y --no-install-recommends \
      postfix postfix-sqlite postfix-pcre \
      rspamd \
      clamav clamav-daemon clamav-freshclam \
      php8.2-fpm php8.2-sqlite3 php8.2-mbstring php8.2-intl php8.2-xml php8.2-curl php8.2-zip php8.2-opcache \
      nginx \
 && rm -rf /var/lib/apt/lists/*

# Dovecot, Sieve og søgeindeks (Xapian) bygges fra kildekode med pakkens egen sti
RUN mkdir /src && cd /src \
 && curl -fsSL https://dovecot.org/releases/2.3/dovecot-${DOVECOT_VERSION}.tar.gz | tar xz \
 && cd dovecot-${DOVECOT_VERSION} \
 && ./configure --prefix=${PREFIX} --sysconfdir=${PREFIX}/etc --localstatedir=/var \
      --with-ssl=openssl --with-sqlite --with-icu --with-bzlib --with-zlib --with-lzma --with-lz4 --with-zstd \
      --without-pam --without-ldap --without-pgsql --without-mysql --without-lua --without-solr \
      --without-docs --disable-static \
 && make -j6 && make install
RUN cd /src \
 && curl -fsSL https://pigeonhole.dovecot.org/releases/2.3/dovecot-2.3-pigeonhole-${PIGEONHOLE_VERSION}.tar.gz | tar xz \
 && cd dovecot-2.3-pigeonhole-${PIGEONHOLE_VERSION} \
 && ./configure --prefix=${PREFIX} --with-dovecot=${PREFIX}/lib/dovecot --without-ldap \
 && make -j6 && make install
RUN cd /src \
 && curl -fsSL https://github.com/slusarz/dovecot-fts-flatcurve/archive/refs/tags/v${FLATCURVE_VERSION}.tar.gz | tar xz \
 && cd dovecot-fts-flatcurve-${FLATCURVE_VERSION} \
 && ./autogen.sh && ./configure --with-dovecot=${PREFIX}/lib/dovecot --prefix=${PREFIX} \
 && make -j6 && make install

# Webmail
RUN mkdir -p /opt && cd /opt \
 && curl -fsSL https://github.com/roundcube/roundcubemail/releases/download/${ROUNDCUBE_VERSION}/roundcubemail-${ROUNDCUBE_VERSION}-complete.tar.gz | tar xz \
 && mv roundcubemail-${ROUNDCUBE_VERSION} roundcube

# Rspamd bygges fra kildekode med pakkens egen sti (Debians version har faste stier)
ARG RSPAMD_VERSION=4.2.3
RUN apt-get update && apt-get install -y --no-install-recommends \
      cmake ragel libluajit-5.1-dev libevent-dev libglib2.0-dev libpcre2-dev libsodium-dev \
      libcurl4-openssl-dev perl libhyperscan-dev libarchive-dev libmagic-dev libunwind-dev \
 && rm -rf /var/lib/apt/lists/*
RUN cd /src \
 && curl -fsSL https://github.com/rspamd/rspamd/archive/refs/tags/${RSPAMD_VERSION}.tar.gz | tar xz \
 && cmake -S rspamd-${RSPAMD_VERSION} -B rspamd-build -DCMAKE_BUILD_TYPE=Release \
      -DCMAKE_INSTALL_PREFIX=${PREFIX} -DCONFDIR=${PREFIX}/etc/rspamd -DRUNDIR=/tmp -DDBDIR=/tmp -DLOGDIR=/tmp \
      -DENABLE_LUAJIT=ON -DENABLE_HYPERSCAN=ON -DENABLE_FASTTEXT=OFF -DENABLE_JEMALLOC=OFF \
      -DENABLE_PCRE2=ON -DSYSTEM_ZSTD=OFF -DSYSTEM_DOCTEST=OFF \
 && cmake --build rspamd-build -j6 && cmake --install rspamd-build

# Roundcube-skin med logoets farver (se theme/make-skin.sh)
RUN apt-get update && apt-get install -y --no-install-recommends node-less && rm -rf /var/lib/apt/lists/*
COPY theme /theme
RUN bash /theme/make-skin.sh

# Lille indlæsningsfil, der gør brugerskift til tomme kald (Postfix uden root)
COPY shim /shim
RUN gcc -shared -fPIC -O2 -o /shim/mpshim.so /shim/mpshim.c

# Login-moduler (PLAIN/LOGIN m.fl.), som Postfix bruger til at logge ind på udgående SMTP-servere
RUN apt-get update && apt-get install -y --no-install-recommends libsasl2-modules && rm -rf /var/lib/apt/lists/*

COPY bundle.sh /bundle.sh
RUN chmod +x /bundle.sh
ENTRYPOINT ["/bundle.sh"]

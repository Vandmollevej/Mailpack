#!/bin/bash
# Laver Roundcube-skinnen "mailpack" ud fra Elastic med logoets farver.
# Farverne er målt direkte i MailPack-logoet:
#   creme    #F9F2E6  (konvolut)
#   kongeblå #0255C9  (konvolutflap)
#   brun     #62200C  (tekst på læderbåndet)
#   kant     #E0D0C0  (skygge på konvolutten)
set -euo pipefail
R=/opt/roundcube/skins
cp -a "$R/elastic" "$R/mailpack"
cat > "$R/mailpack/meta.json" <<'EOF'
{
  "name": "Mailpack",
  "author": "Mailpack (bygget på Elastic af Aleksander Machniak)",
  "license": "Creative Commons Attribution-ShareAlike"
}
EOF

C="$R/mailpack/styles/colors.less"
set_color() { sed -i -E "s|^(@$1:)[[:space:]]+.*;|\1 $2;|" "$C"; grep -q "^@$1: $2;" "$C" || { echo "FEJL: $1 ikke sat"; exit 1; }; }

set_color color-main                               '#0255C9'
set_color color-link                               '#0255C9'
set_color color-black                              '#62200C'
set_color color-border                             '#E0D0C0'
set_color color-layout-sidebar-background          '#F9F2E6'
set_color color-layout-list-background             '#F9F2E6'
set_color color-layout-content-background          '#F9F2E6'
set_color color-layout-header-background           '#F9F2E6'
set_color color-layout-footer-background           '#F9F2E6'
set_color color-taskmenu-background                '#62200C'
set_color color-taskmenu-button-selected-background '#0255C9'
set_color color-taskmenu-button-background-hover   '#0255C9'
set_color color-taskmenu-button-action             '#F9F2E6'

cd "$R/mailpack/styles"
lessc styles.less styles.min.css
lessc print.less print.min.css
lessc embed.less embed.min.css

mkdir -p "$R/mailpack/images"
cp /theme/mailpack-logo.png "$R/mailpack/images/mailpack-logo.png"
grep -c '#0255c9\|#0255C9' styles.min.css

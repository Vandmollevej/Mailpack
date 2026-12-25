require ["fileinto", "mailbox"];

# Rspamd markerer spam i X-Spam-Status ("Yes, score=..."): læg den i Junk
if header :contains "X-Spam-Status" "Yes," {
    fileinto :create "Junk";
    stop;
}

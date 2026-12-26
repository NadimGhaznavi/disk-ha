---
title: "Legacy email setup with msmtp and Gmail"
lang: en
locale: en-US
language_name: English
translation_key: disk-ha-msmtp-gmail-setup
permalink: /pages/msmtp-gmail-setup/
---

[Legacy bare-metal guide]({{ site.baseurl }}{% link pages/legacy.md %}) · [K3s monitor]({{ site.baseurl }}{% link pages/k3s-smart-check.md %})

## Install msmtp

```sh
sudo apt update
sudo apt install msmtp msmtp-mta ca-certificates
```

---

## Generate a Gmail App Password

1. Log in to your Google Account.
2. Go to Security and enable 2-Step Verification (if not already enabled).
3. Search for App passwords in your account search bar.
4. Create a new app password (e.g., name it "diskha").
5. Copy the 16-character app password.

---

## Configure msmtp

The legacy worker runs as root. Its default mail configuration is
`/root/.msmtprc`. Use your Gmail address and the app password in the
example below. Keep the file outside the checkout.

```sh
# Set default values for all accounts
defaults
auth           on
tls            on
tls_starttls   off
tls_trust_file /etc/ssl/certs/ca-certificates.crt
logfile        ~/.msmtp.log

# Gmail account
account        gmail
host           smtp.gmail.com
port           465
from           your-email@gmail.com
user           your-email@gmail.com
password       your-16-char-app-password

# Set gmail as the default account
account default : gmail
```

### Secure the msmtp configuration file

```sh
sudo chown root:root /root/.msmtprc
sudo chmod 600 /root/.msmtprc
```

## Test

Create a test message in `/tmp/test-email.txt`.

```sh
Subject: Test email from msmtp

Hello! This email was sent via Gmail using msmtp.
```

Use your own address to test the worker’s configuration.

```sh
sudo msmtp --file=/root/.msmtprc your-email@gmail.com < /tmp/test-email.txt
```

---

[Documentation index]({{ site.baseurl }}{% link index.md %})

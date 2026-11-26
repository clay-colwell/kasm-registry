#!/usr/bin/env bash
# Kasm invokes this hook as root after container creation.
/usr/bin/desktop_ready || exit
# Do all operations on user-controlled paths as the desktop user.
runuser -u kasm-user -- env HOME=/home/kasm-user /usr/local/bin/stage-browser-passwords
# The initial profile copy has finished. Protect the template from desktop users.
chown root:root /home/kasm-default-profile && chmod 0700 /home/kasm-default-profile
runuser -u kasm-user -- env HOME=/home/kasm-user /usr/local/bin/import-browser-passwords
# Signal completion even if import failed; custom_startup will launch Console.
touch /run/forescout-startup-complete

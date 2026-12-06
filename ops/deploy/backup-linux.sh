#!/bin/sh
# Run only on a configured dedicated server. No automatic backup deletion.
set -eu
was_active=no
if systemctl is-active --quiet jingjing.service; then was_active=yes; fi
resume_service() { if [ "$was_active" = yes ]; then systemctl start jingjing.service; fi; }
trap resume_service EXIT
systemctl stop jingjing.service
stamp=$(date -u +%Y%m%dT%H%M%SZ)
target="/var/backups/jingjing/$stamp"
runuser -u jingjing -- env JINGJING_SERVER_DATA=/var/lib/jingjing /usr/local/bin/node /opt/jingjing/current/ops/cli.mjs recover-dead-locks
runuser -u jingjing -- env JINGJING_SERVER_DATA=/var/lib/jingjing /usr/local/bin/node /opt/jingjing/current/ops/cli.mjs backup "$target"

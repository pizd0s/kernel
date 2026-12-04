#!/bin/sh
# etc/cacert: the authorities a client trusts, Mozilla's as curl's site
# extracts them, a package of that one file, as build.py's cacert_pkg.
. "$(dirname "$0")/../env.sh"

python3 "$S/dev/pkg.py" pack "$B/pkg/etc-cacert.tar.zst" "$(stored etc-cacert)" --file etc/ssl/certs/ca-certificates.crt "$(ext cacert)"

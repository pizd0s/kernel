#!/bin/sh
# rlm/system: the system. Its realm, the links to the files of its
# packages; its image, the packages and the root that names them; and
# rootfs, the one executable a system is, rootfs.wasm with the image
# after it: as build.py's rootfs_image_realm, rootfs_image and rootfs.
# The realm's directory of the store is REALM, the running system's own
# unless told. After bin/rootfs.sh and the script of each of the packages:
# build.py's SYSTEM, in its order.
. "$(dirname "$0")/../env.sh"

packages=
named=

for package in bin-busybox bin-tools bin-fuse2fs bin-inet bin-quic etc-cacert etc-base bin-python bin-mc aux-terminfo bin-doom bin-aot bin-dash \
    bin-bash bin-curl bin-wget; do
    packages="$packages $B/pkg/$package.tar.zst"
    named="$named --package $B/pkg/$package.tar.zst"
done

python3 "$S/dev/pkg.py" realm "$B/realm/rootfs_image.tar.zst" "${REALM:-$(stored rlm-system)}" $packages
python3 "$S/bin/rootfs/image.py" "$B/bin/rootfs/rootfs.img" --realm "$B/realm/rootfs_image.tar.zst" $named --server /bin/tools
python3 "$S/dev/exe.py" "$B/bin/rootfs/rootfs.wasm" "$B/bin/rootfs/rootfs" --tail "$B/bin/rootfs/rootfs.img"

#!/usr/bin/env bash
# Repack an Anyka system.dat (squashfs) with the LocalCam persistence hook.
#
#   ./build_system_dat.sh  system.dat  [system_new.dat]
#
# Appends a hook to /system/bin/ipcam.sh that:
#   - starts a passwordless root telnet on :2323 (dev access)
#   - runs /rom/rc.user (the LocalCam launcher on writable flash)
# Re-packs with the SAME squashfs settings as the original (read with
# `unsquashfs -s`) so the kernel can still mount it.
#
# Needs squashfs-tools (unsquashfs + mksquashfs >= 4.x). On Windows use WSL.
set -euo pipefail

SRC="${1:?usage: build_system_dat.sh system.dat [out.dat]}"
OUT="${2:-system_new.dat}"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

echo ">> original squashfs settings:"
unsquashfs -s "$SRC" | sed -n '1,12p'

COMP="$(unsquashfs -s "$SRC" | sed -n 's/^Compression[[:space:]]*//p')"
BS="$(unsquashfs -s "$SRC" | sed -n 's/^Block size[[:space:]]*//p')"
echo ">> comp=$COMP  block=$BS"

echo ">> extracting..."
unsquashfs -d "$WORK/root" "$SRC" >/dev/null

HOOK="$WORK/root/bin/ipcam.sh"
if grep -q "LocalCam persistence hook" "$HOOK" 2>/dev/null; then
  echo ">> hook already present, skipping append"
else
  cat >> "$HOOK" <<'EOF'

# --- LocalCam persistence hook ---
telnetd -l /bin/sh -p 2323 &
[ -x /rom/rc.user ] && /rom/rc.user &
EOF
  echo ">> hook appended to bin/ipcam.sh"
fi

echo ">> repacking -> $OUT"
rm -f "$OUT"
mksquashfs "$WORK/root" "$OUT" -comp "$COMP" -b "$BS" -all-root -noappend >/dev/null
echo ">> done:"
ls -l "$OUT"
unsquashfs -s "$OUT" | sed -n '1,6p'
echo
echo "NOTE: the new file is usually the same size as the original (it fits the"
echo "same flash slot). Verify its md5 after writing it to /rom/system.dat."

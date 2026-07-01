#!/usr/bin/env bash
set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
workspace="$(cd "$script_dir/.." && pwd)"

CC="${CC:-arm-linux-gnueabihf-gcc}"
PROJECT_DIR="${PROJECT_DIR:-$workspace/project}"
SYSROOT="${SYSROOT:-}"
SRC="${SRC:-$workspace/tools/yolo26n_offline_runner.c}"
OUT="${OUT:-$workspace/tools/bin/yolo26n_offline_runner_glibc230}"
MI_LIB="${MI_LIB:-$PROJECT_DIR/release/chip/ifliegen/ipc/common/glibc/9.1.0/arm/release/mi_libs/dynamic}"
SGS_LIB="${SGS_LIB:-$PROJECT_DIR/release/chip/ifliegen/sgs_common_libs/glibc/9.1.0/arm/release/dynamic}"

if [[ -z "$SYSROOT" ]]; then
  echo "SYSROOT is required; point it at the board-compatible armhf glibc 2.30 sysroot." >&2
  exit 2
fi

for path in \
  "$SRC" \
  "$PROJECT_DIR/release/include/mi_ipu.h" \
  "$PROJECT_DIR/release/include/mi_sys.h" \
  "$SYSROOT/usr/lib/Scrt1.o" \
  "$SYSROOT/usr/lib/crti.o" \
  "$SYSROOT/usr/lib/libc_nonshared.a" \
  "$MI_LIB/libmi_ipu.so" \
  "$MI_LIB/libmi_sys.so" \
  "$MI_LIB/libmi_common.so"
do
  if [[ ! -e "$path" ]]; then
    echo "missing path: $path" >&2
    exit 2
  fi
done

mkdir -p "$(dirname "$OUT")"

crtbegin="$("$CC" -print-file-name=crtbeginS.o)"
crtend="$("$CC" -print-file-name=crtendS.o)"
crtn="$("$CC" -print-file-name=crtn.o)"

"$CC" --sysroot="$SYSROOT" -nostartfiles -Wall -Wextra -O2 \
  -I "$PROJECT_DIR/release/include" \
  "$SYSROOT/usr/lib/Scrt1.o" "$SYSROOT/usr/lib/crti.o" "$crtbegin" \
  "$SRC" "$crtend" "$crtn" \
  -L "$SYSROOT/lib" -L "$SYSROOT/usr/lib" -L "$MI_LIB" -L "$SGS_LIB" \
  -Wl,--sysroot,"$SYSROOT" -Wl,--allow-shlib-undefined \
  -Wl,-rpath-link,"$MI_LIB" -Wl,-rpath-link,"$SGS_LIB" \
  -Wl,-rpath-link,"$SYSROOT/lib" -Wl,-rpath-link,"$SYSROOT/usr/lib" \
  -lmi_ipu -lmi_sys -lmi_common -lcam_fs_wrapper -lcam_os_wrapper -lc \
  "$SYSROOT/usr/lib/libc_nonshared.a" \
  -o "$OUT"

file "$OUT"
sha256sum "$OUT"

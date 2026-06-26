# 2026-06-26 IPU Runtime Format Deep Scan

## Summary

The board does not recognize the current YOLO26n `.img` because the IFLIEGEN
runtime is an `IG02`/`I31` model loader, while the available SGS IPU Toolchain
emits `SGSI` images.

A deeper local package scan found one important split:

- IFLIEGEN SDK/runtime/models use `IG02`.
- The available `SGS_IPU_Toolchain_v1.3.8` uses `SGSI`.
- The extra `Maruko-ILS00_TINY_V1.5.0` package also uses `SGSI` for its `i6c`
  model/runtime path.

So the immediate mismatch is not just a YOLO26n graph issue. It is a model
container/runtime family mismatch.

## IFLIEGEN Runtime

The extracted IFLIEGEN release contains three `libmi_ipu.so` variants:

```text
project/release/chip/ifliegen/usbcam/common/uclibc/9.1.0/arm/release/mi_libs/dynamic/libmi_ipu.so
project/release/chip/ifliegen/ipc/common/uclibc/9.1.0/arm/release/mi_libs/dynamic/libmi_ipu.so
project/release/chip/ifliegen/ipc/common/glibc/9.1.0/arm/release/mi_libs/dynamic/libmi_ipu.so
```

All three contain:

```text
IG02
Model not recognized!!! This model is not SGS offline model
Model version: %s
Model version: %s doesn't match this platform
v1.0.7
ipu_v2/sgs_img_sha256
```

None contains `SGSI`.

The board probe already confirmed this behavior:

```text
YOLO26n SGSI model:
  Model not recognized!!! This model is not SGS offline model
  MI_IPU_GetOfflineModeStaticInfo failed: ret=54 hex=0x36

SDK fr_cos256.img:
  IG02
  I31.0.1_verified_25061010
  MI_IPU_GetOfflineModeStaticInfo ok
  MI_IPU_CreateCHN ok
```

IFLIEGEN bundled model versions include at least:

```text
I31.0.1_verified_25061010
I31.0.3_verified_25111209
I31.0.4_verified_25121011
I31.0.5_verified_26012214
I31.0.6
```

This means the runtime can accept several `I31` model versions, but only after
the outer `IG02` container check passes.

## Current SGS Toolchain

Reverse scan over `SGS_IPU_Toolchain_v1.3.8`:

```text
Files containing SGSI:
  SGS_IPU_Toolchain_v1.3.8/bin/pack_tool
  SGS_IPU_Toolchain_v1.3.8/libs/x86_32/libsgs_simulator.so
  SGS_IPU_Toolchain_v1.3.8/libs/x86_32/libsgs_simulator_offline.so
  SGS_IPU_Toolchain_v1.3.8/Scripts/calibrator_custom/py_libs/_offlinesim.cpython-37m-i386-linux-gnu.so

Files containing IG02:
  none
```

`pack_tool` strings show `SGSI`, and its CLI has no visible option for selecting
`IG02`:

```text
-m --model
-c --cmdEntry
-s --pagesize
-t --encryptiontype
-e --encryptionmode
-p --paddingtype
-o --output
-f --fastrunmodel
```

The current toolchain can parse the generated YOLO26n `SGSI` image, but does not
parse the SDK `IG02` images. This matches the board-side behavior.

## Maruko Package Finding

The extra local package:

```text
Maruko-ILS00V1.5.0-TINY/Maruko-ILS00_TINY_V1.5.0.zip
```

does not contain an SGS/IPU conversion toolchain or OpenDLA package, but its
nested `project` archive contains an `i6c` DLA path:

```text
project/board/i6c/dla_file/hc_fixed.tflite_sgsimg.img
project/release/chip/i6c/ipc/common/uclibc/9.1.0/mi_libs/dynamic/libmi_ipu.so
project/release/chip/i6c/ipc/common/glibc/11.1.0/mi_libs/dynamic/libmi_ipu.so
```

The `i6c` sample model starts with `SGSI`:

```text
file: project/board/i6c/dla_file/hc_fixed.tflite_sgsimg.img
sha256: 318f3495b4c7452349a885f0408480d60bdf80a45b9e3e9265cd9c5072c1d1fa
head: 53 47 53 49 ...
ascii: SGSI
```

The `i6c` runtime also contains `SGSI`, not `IG02`:

```text
project/release/chip/i6c/ipc/common/glibc/11.1.0/mi_libs/dynamic/libmi_ipu.so
sha256: 2e6f1c88e21796c4fa050b9b2df0f6de9b2baa9dc7bfb93e330deb7b96ca3143
strings:
  SGSI
  Model not recognized!!! This model is not SGS offline model
  Model version: %s
  Model version: %s doesn't match this platform
```

This is useful evidence, but it is not a direct replacement for the IFLIEGEN
runtime because the package is for `i6c/maruko`, not `ifliegen/SSC8627`.

## Non-invasive SGSI Runtime Probe

The Maruko glibc `SGSI` runtime was extracted to:

```text
server: ~/sigmastar-yolo26n/work/maruko_sgsi_runtime/
```

Extracted files:

```text
libmi_common.so  e6db2e0881ff125b5fcd280ed7af25847f132cfbe368f1a1873c0928bd114ff7
libmi_ipu.so     2e6f1c88e21796c4fa050b9b2df0f6de9b2baa9dc7bfb93e330deb7b96ca3143
libmi_sys.so     98a27d386937e702e735fed72cb198b2406a006d745c4c4b02f3778fa18da2c1
```

`libmi_ipu.so` requires only:

```text
NEEDED libc.so.6
GLIBC_2.4
GLIBC_2.28
```

The board has glibc 2.30, so the library is loadable in principle.

Recommended probe, once the serial console is readable again:

```sh
mkdir -p /customer/yolo26n/maruko_sgsi_runtime
cd /customer/yolo26n/maruko_sgsi_runtime
wget -O libmi_ipu.so http://192.168.31.211:8766/maruko_sgsi_runtime/libmi_ipu.so
wget -O libmi_sys.so http://192.168.31.211:8766/maruko_sgsi_runtime/libmi_sys.so
wget -O libmi_common.so http://192.168.31.211:8766/maruko_sgsi_runtime/libmi_common.so
sha256sum *.so

cd /customer/yolo26n
LD_LIBRARY_PATH=/customer/yolo26n/maruko_sgsi_runtime:/config/lib \
  ./ipu_model_probe_glibc230 /customer/yolo26n/yolo26n_640x640.img
```

Expected outcomes:

- If it still rejects the model as not recognized, the Maruko runtime is not
  compatible enough to parse this SGS v1.3.8 image.
- If it parses the model but fails on platform/version/device creation, that
  confirms `SGSI` is a different chip/runtime branch and cannot be used directly
  on IFLIEGEN.
- If it reaches tensor descriptors, then we have a surprising temporary path for
  offline probing, but it still must be treated as experimental because the
  runtime was not built for this board.

Do not install these libraries into `/config/lib` or replace the board runtime.
Use only `LD_LIBRARY_PATH` for a one-command test.

## Serial Status

The board is reachable over Ethernet:

```text
192.168.31.230 ping ok
ssh/telnet refused
```

The local serial device exists:

```text
/dev/cu.usbserial-0001
/dev/tty.usbserial-0001
```

But the latest short read over `/dev/cu.usbserial-0001` returned non-UTF8
garbage bytes instead of the shell prompt. The `/dev/tty.usbserial-0001` read
blocked and was stopped. No board-side runtime replacement test was run in this
state.

## Current Conclusion

There are now two clearly identified model families in the local packages:

| Package/runtime | Model magic | Chip path | Usable for IFLIEGEN YOLO26n? |
| --- | --- | --- | --- |
| IFLIEGEN SDK/runtime | `IG02` | `ifliegen` / `SSC8627` | Yes, but needs an `IG02` packer/toolchain |
| SGS IPU Toolchain v1.3.8 | `SGSI` | host converter/simulator | Produces current rejected YOLO26n image |
| Maruko/i6c SDK/runtime | `SGSI` | `i6c` / `maruko` | Probe only, not a clean deployment path |

The clean solution remains: obtain the IFLIEGEN/SSC8627 `IG02` model conversion
package or exact vendor conversion path. The Maruko package gives a possible
temporary experiment for `SGSI` parsing, but not a reliable production route.

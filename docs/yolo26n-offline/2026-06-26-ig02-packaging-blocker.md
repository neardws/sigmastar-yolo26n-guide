# 2026-06-26 YOLO26n IG02 Packaging Blocker

## Summary

The current YOLO26n conversion produces an SGS v1.3.8 `SGSI` image. The IFLIEGEN
board IPU runtime accepts the SDK-provided `IG02` images, but rejects the YOLO26n
`SGSI` image before channel creation.

This is a packaging/runtime format mismatch. It should not be fixed by changing
the first four bytes of the file.

## Evidence

Current YOLO26n artifact:

```text
server: ~/sigmastar-yolo26n/work/yolo26n_headsplit3/yolo26n_640x640.img
board:  /customer/yolo26n/yolo26n_640x640.img
sha256: 5eeb7af3c8935b036d0bb7e0b8dd6bb8a0cc5506dcab42e397b9be2290591aa1
size:   11800576
header: 53 47 53 49 ...
ascii:  SGSI
```

The SGS v1.3.8 parser can parse this file:

```text
SGS_HEADER size 5036
SGS_MAGIC SGSI
SGS_SDK_VERSION 1.3.8_verified_26042315
SGS_INPUT_SIZE 1
Input[0]:
  |---Type UINT8
  |---Stride 16
  |---Shape: 1 x 1 x 1 x 1 x 1 x 640 x 640 x 3
SGS_OUTPUT_SIZE 1
output[0]:
  |---Type INT16
  |---Stride 8400
  |---Shape: 1 x 1 x 1 x 1 x 1 x 1 x 84 x 8400
SGS_MODEL_SIZE 3106504
SGS_OFFLINE_CMD_SIZE 8681036
SGS_BUFFER_SIZE 8294400
SGS_PAGE_SIZE 4096
```

Board probe result:

```text
Model not recognized!!! This model is not SGS offline model
MI_IPU_GetOfflineModeStaticInfo failed: ret=54 hex=0x36
```

SDK control model:

```text
model:  project/board/ifliegen/dla_file/ipu_net/fr/fr_cos256.img
sha256: 36c6d2973ef0e913a23ee64555ab04b670908086ec560a1481a42c73b50f15e8
size:   16384
header: 49 47 30 32 ...
ascii:  IG02
version string: I31.0.1_verified_25061010
```

Other SDK models use the same `IG02` header with related version strings:

```text
project/board/ifliegen/dla_file/ipu_net/det/sdy48s.img
  IG02, I31.0.3_verified_25111209

project/board/ifliegen/dla_file/ipu_net/bnr/common/S1-S_1920x1080_1_1_1318257160_fps22.0_ALG.v14.V5p.08.01_ISO.n_I31.0.4_verified_25121011.img
  IG02, I31.0.4_verified_25121011
```

## Local Toolchain Check

The local `SGS_IPU_Toolchain_v1.3.8` package contains:

```text
bin/pack_tool
bin/sgs_compiler
bin/parse_img
```

`pack_tool` exposes only model/cmdentry/page/encryption/output options:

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

It does not expose an `IG02` or legacy format option. `strings` shows `SGSI` in
`pack_tool`, while the board `libmi_ipu.so` shows `IG02` and the exact rejection
message:

```text
Model not recognized!!! This model is not SGS offline model
```

The toolchain parser can parse the YOLO26n `SGSI` image, but does not parse the
SDK `IG02` images. This confirms that the bundled v1.3.8 packer/parser and the
board runtime are on different image container families.

## Header Structure Check

A direct header comparison shows the two containers are not interchangeable.

The current YOLO26n `SGSI` image begins with tensor metadata in the first
header words:

```text
0000  53 47 53 49 01 00 00 00 01 00 00 00 01 00 00 00  SGSI............
0010  01 00 00 00 01 00 00 00 80 02 00 00 80 02 00 00  ................
0020  03 00 00 00 10 00 00 00 03 00 00 00 00 00 00 00  ................
```

The SDK `IG02` images instead begin with an I31 runtime version string and
multiple 64-bit-looking offset/size fields:

```text
0000  49 47 30 32 00 00 00 00 02 00 00 00 02 00 00 00  IG02............
0010  49 33 31 2e 30 2e 31 5f 76 65 72 69 66 69 65 64  I31.0.1_verified
0020  5f 32 35 30 36 31 30 31 30 00 00 00 00 00 00 00  _25061010.......
0050  00 20 00 00 00 00 00 00 00 00 00 00 00 00 00 00  . ..............
0060  00 40 00 00 00 00 00 00 00 00 00 00 00 00 00 00  .@..............
```

Other SDK models follow the same pattern:

```text
IG02, I31.0.3_verified_25111209
IG02, I31.0.4_verified_25121011
```

So a header-only rewrite would at best pass the magic check and then fail on
layout/version/hash/section fields. It is not a credible path to a runnable
YOLO26n model.

## Runtime Recognition Path

The IFLIEGEN `libmi_ipu.so` files are built with debug symbols. Disassembly of
the glibc runtime confirms that the rejection happens inside the runtime model
header check, not in the sample probe.

`MI_IPU_GetOfflineModeStaticInfo` reads the first 8192 bytes and compares the
first four bytes against `IG02`:

```text
000080d2  read 0x2000 bytes from model
000080f6  load expected string
000080fe  model header pointer
00008100  strncmp(header, "IG02", 4)
00008106  branch to failure if not equal
00008248  return 0x36
```

The same `.rodata` block contains the expected magic and failure message:

```text
a07c  49 47 30 32 00 00 00 00 4d 6f 64 65 6c 20 6e 6f  IG02....Model no
a08c  74 20 72 65 63 6f 67 6e 69 7a 65 64 21 21 21 20  t recognized!!!
a09c  54 68 69 73 20 6d 6f 64 65 6c 20 69 73 20 6e 6f  This model is no
a0ac  74 20 53 47 53 20 6f 66 66 6c 69 6e 65 20 6d 6f  t SGS offline mo
a0bc  64 65 6c 0a                                      del.
```

`_MI_IPU_CreateCHNWrap` performs the same magic check, then checks that the
version string at offset `0x10` starts with `I31`:

```text
0000467c  strncmp(header, "IG02", 4)
0000468a  branch to failure if not equal
00004698  compare header[0x10] with 'I'
000046fa  compare header[0x11] with '3'
00004700  compare header[0x12] with '1'
```

This explains the board behavior:

- the YOLO26n `SGSI` image fails the first `IG02` magic check and returns
  `ret=54`;
- even a fake magic rewrite would then face the `I31` version and section-field
  checks;
- the runtime has no visible `SGSI` compatibility path.

## Search Result

Searched the extracted IFLIEGEN `sdk`, `project`, and `SGS_IPU_Toolchain_v1.3.8`
trees for IPU/DLA/model/compiler/pack tools. The only host-side model packer
found is the SGS v1.3.8 `pack_tool`, which emits `SGSI`.

The `Maruko-ILS00_TINY_V1.5.0.zip` package was checked by listing its archive
contents. It contains board tools, flash tools, and cross toolchains, but no
OpenDLA/SGS conversion package or `IG02` model packer.

A broader archive manifest scan over the local IFLIEGEN package found:

- no `OpenDLAModel`;
- no `image-dev_model_convert.tar`;
- no alternate `SGS_IPU_Toolchain`;
- no host-side `IG02` packer;
- only SDK-provided prebuilt `I31.*.img` models under `project/board/ifliegen/dla_file/ipu_net/`.

The IFLIEGEN SDK IPU runtime libraries were also checked:

```text
project/release/chip/ifliegen/usbcam/common/uclibc/9.1.0/arm/release/mi_libs/dynamic/libmi_ipu.so
project/release/chip/ifliegen/ipc/common/uclibc/9.1.0/arm/release/mi_libs/dynamic/libmi_ipu.so
project/release/chip/ifliegen/ipc/common/glibc/9.1.0/arm/release/mi_libs/dynamic/libmi_ipu.so
```

Each contains `IG02`, `Model not recognized!!! This model is not SGS offline model`,
and `Model version: %s doesn't match this platform`. None contains `SGSI`.

The reverse check over `SGS_IPU_Toolchain_v1.3.8` found no file containing
`IG02`.

Some IFLIEGEN tool archives have misleading suffixes: several `*.tar.gz` files
under `Ifliegen_ILSSV02C11/Tools/` are actually zip archives. They were checked
again with zip listing. The hits are unrelated UI/flash/calibration utilities;
none contains IPU/OpenDLA/SGS model conversion tools.

The `*.7z` archives under `Ifliegen_ILSSV02C11/Tools/` were also listed with
`bsdtar`; none contains IPU/OpenDLA/SGS model conversion tools.

## Alternative Runtime Path Check

The public `mi_ipu` header exposes one model-loading API family:

```text
MI_IPU_GetOfflineModeStaticInfo
MI_IPU_CreateCHN
MI_IPU_CreateCHNWithUserMem
MI_IPU_GetInOutTensorDesc
MI_IPU_Invoke / MI_IPU_Invoke2 / MI_IPU_SubNetInvoke
```

There is no separate API for SGS v1.3.8 `SGSI` images.

The higher-level SDK DLA samples and `libsgsalgo_*` libraries do not bypass this
check. Their strings and source references show they call the same runtime APIs:

```text
MI_IPU_GetOfflineModeStaticInfo
MI_IPU_CreateDevice
MI_IPU_CreateCHN
MI_IPU_GetInOutTensorDesc
MI_IPU_Invoke
```

So trying the detection demo or `sgs_det` wrapper with the current YOLO26n
`SGSI` image would fail at the same model recognition gate.

## Public Documentation Check

The public CoMake IPU Toolchain documentation describes `OpenDLAModel` as the
reference deployment package that wraps IPU Toolchain conversion commands and
contains ONNX models, config examples, preprocessing scripts, and `convert.sh`:

```text
https://doc.comake.online/IPU_Sigdoc_zh/index.html
https://doc.comake.online/SGS_IPU_Toolchain_25111209-S21_zh/module/OpenDLA/OpenDLA.html
```

The same documentation says the full customer release tool layout is expected
to include:

```text
IPU_SDK_Release/
  docker/
  SGS_IPU_Toolchain/
  OpenDLAModel/
```

and that these development tools are provided by FAE.

For YOLOv8, the public OpenDLA page says `OpenDLAModel` corresponds to the
contents extracted from `image-dev_model_convert.tar`, and the conversion is
run inside the SGS Docker environment:

```text
cd /work/SGS_XXX/OpenDLAModel
bash convert.sh -a detection/yolov8 -c config/detection_yolov8.cfg -p SGS_IPU_Toolchain_absolute_path -s false
```

It also states that `CHIP_LIST` in the detection config must match the board
platform, otherwise the model cannot run on the device.

The public chip support list includes `iford`, `ifado`, and `pcupid`, but not
`ifliegen` by name. Because our board package is named `ifliegen` and the
runtime models are `I31.*`/`IG02`, this mapping still needs vendor confirmation
instead of guessing a different chip name.

## Conclusion

With the files currently available locally, there is no safe path to repackage
YOLO26n from `SGSI` into the board-accepted `IG02` offline model format.

The next required input is one of:

- the vendor IPU/OpenDLA package, including `image-dev_model_convert.tar` or
  equivalent `OpenDLAModel`, that emits `IG02` for IFLIEGEN/SSC8627;
- the exact packer for `I31.0.1_verified_25061010`, `I31.0.3_verified_25111209`,
  or the runtime-compatible I31 family;
- a runtime package for this board that explicitly accepts SGS v1.3.8 `SGSI`
  images and is compatible with the installed kernel driver.

Until one of those is available, runner work should stay paused. The board-side
probe already proves that the API path works with SDK `IG02` models and fails
only at YOLO26n image recognition.

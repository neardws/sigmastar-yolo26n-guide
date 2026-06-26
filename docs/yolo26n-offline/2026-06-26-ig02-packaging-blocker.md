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

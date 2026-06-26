# 2026-06-26 Vendor Request for YOLO26n on IFLIEGEN

## Goal

Run offline single-image YOLO26n inference on the IFLIEGEN board with SoC
`SSC8627`.

## Board Runtime

```text
board: IFLIEGEN
SoC: SSC8627
kernel: Linux 4.9.84
rootfs ABI: glibc 2.30 armhf
IPU runtime: mi_ipu lib/driver v1.0.7
IPU module build: project_commit.e011565 sdk_commit.d0b70b1 sdklinux_commit.f3e02de build_time.2026-04-09_18-22-02
accepted model header: IG02
accepted model versions seen in SDK: I31.0.1_verified_25061010, I31.0.3_verified_25111209, I31.0.4_verified_25121011
```

## Current Failure

The current locally generated YOLO26n model is an SGS v1.3.8 `SGSI` image:

```text
file: yolo26n_640x640.img
sha256: 5eeb7af3c8935b036d0bb7e0b8dd6bb8a0cc5506dcab42e397b9be2290591aa1
header: SGSI
sdk version: 1.3.8_verified_26042315
input: UINT8 1x640x640x3
output: INT16 1x84x8400
```

The board rejects it before channel creation:

```text
Model not recognized!!! This model is not SGS offline model
MI_IPU_GetOfflineModeStaticInfo failed: ret=54 hex=0x36
```

The same probe successfully opens SDK `IG02` model `fr_cos256.img`, so the
board-side `mi_ipu` path is working.

## Requested Files or Answers

Please provide the minimum package or exact guidance needed to generate a
board-accepted `IG02` offline model for IFLIEGEN/SSC8627:

1. `image-dev_model_convert.tar` or equivalent `OpenDLAModel` package for this
   board family.
2. The matching `SGS_IPU_Toolchain` package that emits `IG02` / `I31.*` models
   compatible with the above runtime.
3. The correct `CHIP_LIST` value for this board, for example whether it is
   `ifliegen`, `iford`, `ifado`, `pcupid`, or another internal platform name.
4. The correct model/runtime version target for this board, for example
   `I31.0.1_verified_25061010`, `I31.0.3_verified_25111209`, or another value.
5. Whether the installed board runtime can be upgraded to accept SGS v1.3.8
   `SGSI` images. If yes, please provide the full matching runtime package and
   kernel-driver compatibility notes.

## Validation Command

The package is sufficient once a generated YOLO26n `.img` passes this existing
board probe:

```sh
cd /customer/yolo26n
LD_LIBRARY_PATH=/config/lib ./ipu_model_probe_glibc230 /customer/yolo26n/yolo26n_640x640.img
```

Expected first gate:

```text
MI_IPU_GetOfflineModeStaticInfo ok
MI_IPU_CreateDevice ok
MI_IPU_CreateCHN ok
MI_IPU_GetInOutTensorDesc ok
```

After that gate passes, we can build the offline image runner around
`MI_IPU_Invoke`.

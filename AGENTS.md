# Agent Notes

## Objective

Deploy official `YOLO26n` on the Sigmastar IFLIEGEN board and get offline single-image inference running.

Use the existing IFLIEGEN SDK/IPU path first. Do not build a new framework until the vendor sample path is proven insufficient.

V1 scope is offline image inference only. Do not add camera, RTSP, display, overlay UI, or firmware flashing work unless the user explicitly changes scope.

## Ground Truth

- Workspace: `/Users/neardws/Documents/sigmastar`
- Git remote: `https://github.com/neardws/sigmastar.git`
- Board serial: `/dev/cu.usbserial-0001`, `115200 8N1`
- Board SoC: `SSC8627`
- Board model: `IFLIEGEN`
- Kernel: `Linux 4.9.84`
- Userland route: glibc 2.30 armhf, writable `/config` and `/customer`
- IPU runtime: `mi_ipu` lib/driver `v1.0.7`
- Kernel log chip hint: `chipidx 18, revision 1`
- IPU module build: `project_commit.e011565 sdk_commit.d0b70b1 sdklinux_commit.f3e02de build_time.2026-04-09_18-22-02`
- Build server: `ssh neardws@192.168.31.211`
- Server workspace: `~/sigmastar-yolo26n`
- CoMake source page: `https://dev.comake.online/home/article/7055`

## Do First

1. Read `README.md` and `docs/board-baseline/2026-06-26-ifliegen-serial.md`.
2. Read `docs/board-baseline/2026-06-26-ifliegen-ipu-runtime.md`.
3. Read `docs/yolo26n-offline/2026-06-26-headsplit-sgs-img.md`.
4. Read `docs/yolo26n-offline/2026-06-26-board-img-transfer.md`.
5. Read `docs/yolo26n-offline/2026-06-26-server-bringup.md`.
6. Confirm Git status. Stage only intentional doc or source files; large vendor packages are local inputs, not repo content.
7. Use the build server for extraction, model export, conversion, and cross compilation.
8. Treat `YOLO26n` as the target model. Do not silently replace it with YOLOv8n; the CoMake YOLOv8n article is only the deployment pattern.

## Local Inputs

Use these first:

- `Ifliegen_ILSSV02C11/SourceCode/sdk-Ifliegen_ILSSV02C11.tar.gz`
- `Ifliegen_ILSSV02C11/SourceCode/project-Ifliegen_ILSSV02C11.tar.gz`
- `Ifliegen_ILSSV02C11/Tools/ToolChain/arm-linaro-linux-uclibcgnueabihf-9.1.0.tar.gz`
- `SGS_IPU_Toolchain_v1.3.8(1).tar.xz`

Known bad or suspect inputs:

- `Ifliegen_ILSSV02C11/Tools/ToolChain/gcc-linaro-9.1.0-2019.11-x86_64_arm-eabi.tar.gz`
- `Ifliegen_ILSSV02C11/Tools/ToolChain/gcc-linaro-9.1.0-2020.07-x86_64_arm-linux-gnueabihf.tar.gz`

Both failed full extraction. However, the `arm-linux-gnueabihf` package did
partially extract a usable glibc 2.30 sysroot under:

```text
~/sigmastar-yolo26n/gcc-linaro-9.1.0-2020.07-x86_64_arm-linux-gnueabihf/arm-linux-gnueabihf/libc
```

Use that sysroot only as a compatibility link target; do not treat the package
as a complete compiler until re-copied or replaced.

## Build Server Setup

Minimal setup commands from the local Mac:

```bash
ssh neardws@192.168.31.211 'mkdir -p ~/sigmastar-yolo26n/vendor'
rsync -avP \
  Ifliegen_ILSSV02C11/SourceCode/sdk-Ifliegen_ILSSV02C11.tar.gz \
  Ifliegen_ILSSV02C11/SourceCode/project-Ifliegen_ILSSV02C11.tar.gz \
  Ifliegen_ILSSV02C11/Tools/ToolChain/arm-linaro-linux-uclibcgnueabihf-9.1.0.tar.gz \
  'SGS_IPU_Toolchain_v1.3.8(1).tar.xz' \
  neardws@192.168.31.211:~/sigmastar-yolo26n/vendor/
```

On the server:

```bash
cd ~/sigmastar-yolo26n
tar -xzf vendor/arm-linaro-linux-uclibcgnueabihf-9.1.0.tar.gz
tar -xzf vendor/sdk-Ifliegen_ILSSV02C11.tar.gz
tar -xzf vendor/project-Ifliegen_ILSSV02C11.tar.gz
tar -xJf 'vendor/SGS_IPU_Toolchain_v1.3.8(1).tar.xz'
export PATH="$PWD/arm-linaro-linux-uclibcgnueabihf-9.1.0/bin:$PATH"
arm-linaro-linux-uclibcgnueabihf-gcc -v
```

Verified server-side compiler:

- `arm-linaro-linux-uclibcgnueabihf-gcc (crosstool-NG 1.24.0) 9.1.0`
- Ubuntu package `arm-linux-gnueabihf-gcc` can compile glibc runner probes, but
  must be linked against the board-compatible glibc 2.30 sysroot. Its default
  Ubuntu 24.04 sysroot emits `GLIBC_2.34` and will not run on the board.

If SSH resets, retry once before changing assumptions; earlier probes showed the server is usable but can be flaky.

## Current YOLO26n Artifacts

Artifacts live on the server under `~/sigmastar-yolo26n/artifacts/yolo26n/`; do not copy them into this Git repo unless explicitly asked.

Known checksums from 2026-06-26:

- `yolo26n.pt`: `9b09cc8bf347f0fc8a5f7657480587f25db09b34bf33b0652110fb03a8ad4fef`
- `yolo26n.onnx`: `9fe3058874b753510b01f153fbfdc648062567e7d9907f8f313a126c8bb18647`
- `yolo26n_raw.onnx`: `27df8137c4624b49ed43ba4a7501daa766c71553400645bcad292ad67eb3bd8a`
- `yolo26n_raw_resize_sizes_sgs.onnx`: `c7e8f56ab0aa459a24a19c66eaa9a9ece554f3fd49a968e1e468d16bf9635189`
- `yolo26n_raw_resize_sizes_sgs_headsplit.onnx`: `0c3b4655801d8dfacda49c1d3ef689310dea491ecfbba9412a45719c6800bb6f`
- `Debug_yolo26n_raw_resize_sizes_sgs_i31_float.sim`: `511dd823093e10485776d73d18b07f323118dbd4a6592283402823273fdce196`
- `yolo26n_640x640.img`: `5eeb7af3c8935b036d0bb7e0b8dd6bb8a0cc5506dcab42e397b9be2290591aa1`
- Board copy: `/customer/yolo26n/yolo26n_640x640.img`, same SHA256, copied over Ethernet after temporarily setting board `eth0` to `192.168.31.230/24`.

Export command source:

- `scripts/export_yolo26n_onnx.py`

Experimental SGS Debug conversion source:

- `scripts/sgs_i31_debug_convert.py`

## Current Status

The supplied `SGS_IPU_Toolchain_v1.3.8(1).tar.xz` now produces a server-side YOLO26n `.img` through the old SDK `1` route, after applying the head-split ONNX patch.

Observed boundaries:

- Default toolchain version is `VERSION = '1.3.8_verified_26042315'`, so `get_sdk_version()` is `1`.
- `--soc_version SSC8627` is accepted syntactically, but `set_soc_version("SSC8627")` does not update `calibrator_custom.versions.VERSION`; conversion remains on SDK version `1`.
- Forcing `SSC8627.0.0` prints `Not Found version: SSC8627.0.0` and fails early.
- Default conversion of raw YOLO26n fails on a `MatMul` limitation.
- The working patch splits each 2-head 4D attention `MatMul` into two 1-head 3D `MatMul` nodes and concatenates the result.
- Forcing the I31 path plus ONNX `Resize` size patching reaches Debug model generation.
- The bundled runtime backend exposes `py_wrapper1`, but not a usable I31 pywrapper; converting the I31 Debug model back to float fails.
- Brute-forcing the visible internal version names did not produce a float `.sim`: default and `Q_0` hit the YOLO26n `MatMul` limit, while non-default names fail earlier in the bundled TFLite schema/runtime path.
- The board-side loader contains `Model version: %s doesn't match this platform`, and the board reports `chipidx 18, revision 1`; the generated `.img` still needs board-side load validation.

Next useful action is to run the existing IFLIEGEN DLA/IPU sample path with `yolo26n_640x640.img`. Do not write a new runner until the board accepts the generated model.

## Deployment Plan

Stop at the first working rung:

1. Run the board's existing DLA/IPU demo without YOLO26n changes.
2. Validate a known bundled detection model from `project/board/ifliegen/dla_file/ipu_net/det/`.
3. Convert or obtain YOLO26n as an SGS offline model.
4. Validate the offline model with board-side simulator or the smallest available DLA/IPU sample.
5. Only then modify the camera pipeline or postprocess.

Current board probe result:

- SDK `fr_cos256.img` starts successfully and returns tensor descriptors.
- Current YOLO26n `yolo26n_640x640.img` fails at `MI_IPU_GetOfflineModeStaticInfo`
  with `ret=54 hex=0x36` and `Model not recognized!!! This model is not SGS offline model`.
- SDK model header prefix bytes are `IG02`; current YOLO26n image header prefix is `SGSI`.
- Do not try a header-only rewrite from `SGSI` to `IG02`; the container schemas differ.
- Do not write the offline image runner until YOLO26n is packaged as a runtime-accepted `IG02` model.

Relevant extracted paths:

- `project/board/ifliegen/dla_file/ipu_net/README.md`
- `project/board/ifliegen/dla_file/ipu_net/det/`
- `sdk/verify/sample_code/source/ifliegen/dla/det_demo/`
- `sdk/verify/sample_code/applications/mixer/app_amigos/preview/`
- `sdk/verify/sample_code/source/internal/dla/`
- `project/release/include/mi_ipu.h`
- `project/release/chip/ifliegen/*/common/uclibc/9.1.0/arm/release/mi_libs/dynamic/libmi_ipu.so`

## Model Notes

The CoMake YOLOv8n article says the deployment pattern is:

- Convert model to ONNX.
- Convert ONNX to an SGS offline model with IPU Toolchain.
- Match input tensor shape and format from `MI_IPU_GetInOutTensorDesc`.
- Configure SCL output to model input width, height, and format.
- Feed SCL output into the IPU pipeline.
- Adjust decode/postprocess for the model output.

For YOLO26n, verify these instead of assuming YOLOv8n compatibility:

- ONNX export works with operators supported by SGS IPU Toolchain.
- Input format can be `YUV_NV12` or another board-friendly format.
- Input shape is known, likely `640x640` but must be checked from the converted model.
- Output tensor layout and decode logic match YOLO26n, not just YOLOv8n.
- The target `soc_version` is `SSC8627`; do not hard-code `PCUPID` or replace it with another chip unless the local toolchain/docs confirm that mapping.

## Boundaries

- Do not extract multi-GB vendor archives into the Git repo unless explicitly asked.
- Do not commit local vendor packages, board images, or toolchain tarballs by accident.
- Do not reflash the board as a first step.
- Do not edit boot partitions or `/config` startup scripts until an existing sample has been run manually.
- Prefer one existing sample modified narrowly over a new app.

## Success Criteria

Minimum success:

- A command on the board runs YOLO26n inference and prints detections or writes an output artifact.

Better success:

- The model runs in a camera pipeline and overlays or logs detections in real time.

Record every successful board command and output in `docs/board-baseline/` or a new dated doc under `docs/`.

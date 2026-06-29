# Sigmastar IFLIEGEN YOLO26n Offline Inference

This private repository tracks the evidence, commands, and small scripts for bringing official `YOLO26n` up on the Sigmastar IFLIEGEN board.

## Goal

Run offline single-image `YOLO26n` inference on the board through the Sigmastar IPU path.

The shortest useful path is:

1. Export official `yolo26n.pt` to ONNX on `ssh neardws@192.168.31.211`.
2. Convert ONNX to an SGS/IPU offline model.
3. Build or reuse the smallest board runner with a fixed command:
   `yolo26_offline -m model.img -i image.yuv -o output.bin`
4. Pull `output.bin` back to the server and decode/compare it there.

Camera, RTSP, real-time display, UI overlays, and firmware reflashing are out of scope for v1.

## Current Status

Server-side model export is working. The official `yolo26n.pt` loads through Ultralytics, PyTorch inference on the fixed `bus.jpg` test image works, and ONNX export works for both:

- End-to-end YOLO26 output: `output0 [1, 300, 6]`
- Raw tensor output for server-side decode: `output0 [1, 84, 8400]`

The old SGS `1.3.8` route can produce an `.img`, but that artifact uses the
wrong container for this board and is rejected by the runtime. The newer
`SGS_IPU_Toolchain_26042818` route with `--soc_version ifliegen` produces an
`IG02` model for `I31.0.6_verified_26042818`; the board accepts it and runs one
offline YOLO26n invoke successfully. See
[docs/yolo26n-offline/2026-06-29-ifliegen-yolo26n-invoke.md](docs/yolo26n-offline/2026-06-29-ifliegen-yolo26n-invoke.md).

The board `output0 [300,6]` result has also been decoded back to original image
coordinates and compared against ONNX/PyTorch references. At `conf >= 0.25`, all
three paths produce 5 detections with no class mismatches. See
[docs/yolo26n-offline/2026-06-29-output0-decode-alignment.md](docs/yolo26n-offline/2026-06-29-output0-decode-alignment.md).

The offline invoke path now has a layered evaluation suite covering resource
usage, latency stability, single-image Board / ONNX / PyTorch fidelity, and COCO
val2017 subset AP with Ground Truth. The formal small benchmark uses `N=500`
images selected with `seed=8627`; the board path reaches `0.4098 AP`,
`0.5579 AP50`, and a long-run pure-IPU mean latency of `19.172 ms`
(`52.16 FPS`). See
[docs/yolo26n-offline/2026-06-29-yolo26n-evaluation-suite.md](docs/yolo26n-offline/2026-06-29-yolo26n-evaluation-suite.md).

## Current Board

Serial baseline is archived at [docs/board-baseline/2026-06-26-ifliegen-serial.md](docs/board-baseline/2026-06-26-ifliegen-serial.md). IPU runtime details are archived at [docs/board-baseline/2026-06-26-ifliegen-ipu-runtime.md](docs/board-baseline/2026-06-26-ifliegen-ipu-runtime.md).

Known facts from the board:

- SoC: `SSC8627`
- Device-tree model: `IFLIEGEN`
- Kernel: `Linux 4.9.84`
- CPU: ARMv7, 2 cores
- Root filesystem: read-only `squashfs`
- Writable mounts: `/config`, `/customer`
- Storage: 128 MiB SLC NAND, UBIFS for writable partitions
- Network: `eth0` has `192.168.1.30/24`, but showed `NO-CARRIER` during capture
- Serial console: `/dev/cu.usbserial-0001`, `115200 8N1`
- IPU runtime: `mi_ipu` lib/driver `v1.0.7`
- Kernel log chip hint: `chipidx 18, revision 1`
- IPU module build: `project_commit.e011565 sdk_commit.d0b70b1 sdklinux_commit.f3e02de build_time.2026-04-09_18-22-02`
- Board-side loader contains a model-version mismatch check, so the SGS `.img` must match this runtime

## Local Materials

Important local inputs:

- `Ifliegen_ILSSV02C11/Ifliegen_ILSSV02C11_ReadMe.txt` - vendor package unpacking notes
- `Ifliegen_ILSSV02C11/SGSDocs/` - local Sigmastar documentation archives
- `Ifliegen_ILSSV02C11/Image/image.tar.gz` - reference images
- `Ifliegen_ILSSV02C11/SourceCode/sdk-Ifliegen_ILSSV02C11.tar.gz` - SDK source
- `Ifliegen_ILSSV02C11/SourceCode/project-Ifliegen_ILSSV02C11.tar.gz` - board project source and bundled DLA/IPU assets
- `Ifliegen_ILSSV02C11/Tools/ToolChain/arm-linaro-linux-uclibcgnueabihf-9.1.0.tar.gz` - usable cross compiler for the current uClibc board route
- `SGS_IPU_Toolchain_v1.3.8(1).tar.xz` - IPU conversion and simulation toolchain

Toolchain integrity checked:

- `arm-linaro-linux-uclibcgnueabihf-9.1.0.tar.gz`: OK
- `gcc-linaro-9.1.0-2019.11-x86_64_arm-eabi.tar.gz`: gzip test failed
- `gcc-linaro-9.1.0-2020.07-x86_64_arm-linux-gnueabihf.tar.gz`: gzip test failed

Use the uClibc toolchain first because the live board rootfs and packaged release paths are uClibc-oriented.

## Build Host

Use the server for extraction and compilation:

```bash
ssh neardws@192.168.31.211
```

Verified once:

- Hostname: `ubun`
- OS: Ubuntu x86_64
- Has `gcc` and `make`
- Root filesystem had about 685 GB free during the check

Main workspace on the server:

```bash
~/sigmastar-yolo26n
```

Use the server for large artifacts only. Keep this Git repo limited to documentation, scripts, and run records.

## Useful References

The requested CoMake page is a link hub: [Comake Pi D1 热帖大合集](https://dev.comake.online/home/article/7055).

Most relevant linked articles:

- [板端部署 yolov8n 模型](https://dev.comake.online/home/article/8217) - closest deployment pattern; use as the YOLO26n reference path, not as a model-equivalence assumption
- [IPU Detection 功能详解](https://dev.comake.online/home/article/9106) - explains DLA library vs OpenDLA-style model deployment
- [AI开发 IPU 的使用入门](https://dev.comake.online/home/article/7339) - explains camera to IPU pipeline and demo shape
- [IPU ToolChain Docker 环境搭建](https://dev.comake.online/home/article/7278) - conversion environment pattern
- [IPU 开发使用参考](https://dev.comake.online/home/article/7016) - board-side validation tools such as `dla_simulator`
- [第三方 bin/lib 打包](https://dev.comake.online/home/article/8254) - how to place custom binaries and libraries into images

Local SDK paths worth checking after extraction:

- `project/board/ifliegen/dla_file/ipu_net/README.md`
- `project/board/ifliegen/dla_file/ipu_net/det/`
- `sdk/verify/sample_code/source/ifliegen/dla/det_demo/`
- `sdk/verify/sample_code/applications/mixer/app_amigos/preview/`
- `project/release/chip/ifliegen/*/common/uclibc/9.1.0/arm/release/mi_libs/dynamic/libmi_ipu.so`
- `project/release/include/mi_ipu.h`

## Scripts

- [scripts/export_yolo26n_onnx.py](scripts/export_yolo26n_onnx.py) exports official `YOLO26n` ONNX variants, patches fixed `Resize` sizes for SGS, and creates the head-split ONNX used by the old SGS route.
- [scripts/compare_yolo26n_board_output.py](scripts/compare_yolo26n_board_output.py) decodes board `output0 [300,6]`, reverses letterboxing, and compares with ONNX/PyTorch references.
- [scripts/evaluate_yolo26n_coco_subset.py](scripts/evaluate_yolo26n_coco_subset.py) runs the fixed COCO val2017 subset evaluation across Board, ONNX, and PyTorch outputs.
- [scripts/make_yolo26n_result_visuals.py](scripts/make_yolo26n_result_visuals.py) renders detection, latency, resource, AP, and COCO error-example PNGs.
- [scripts/sgs_i31_debug_convert.py](scripts/sgs_i31_debug_convert.py) reproduces the experimental Debug conversion for the SSC8627 bring-up inside the SGS toolchain process.
- [scripts/yolo26n_sgs_convert.sh](scripts/yolo26n_sgs_convert.sh) is the minimal direct SGS conversion wrapper. It uses Docker for ONNX to float and float to fixed, then runs the 32-bit compiler tools on the host.
- [scripts/yolo26n_preprocess.py](scripts/yolo26n_preprocess.py) is the YOLO26n calibration preprocessing script.
- [tools/yolo26n_offline_runner.c](tools/yolo26n_offline_runner.c) is the
  board-side offline invoke runner used for YOLO26n board runs and parseable
  latency/resource logs.

## Next Step

Use the evaluation suite as the offline baseline. The next separate benchmark is
either full COCO val2017 or an end-to-end camera pipeline FPS run.

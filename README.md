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

SGS conversion is not yet producing a deployable board `.img`. The supplied `SGS_IPU_Toolchain_v1.3.8(1).tar.xz` can generate an experimental Debug intermediate after ONNX resize patching and schema mapping, but the bundled runtime backend does not load it as a float `.sim`. The detailed run log is in [docs/yolo26n-offline/2026-06-26-server-bringup.md](docs/yolo26n-offline/2026-06-26-server-bringup.md).

## Current Board

Serial baseline is archived at [docs/board-baseline/2026-06-26-ifliegen-serial.md](docs/board-baseline/2026-06-26-ifliegen-serial.md).

Known facts from the board:

- Device-tree model: `IFLIEGEN`
- Kernel: `Linux 4.9.84`
- CPU: ARMv7, 2 cores
- Root filesystem: read-only `squashfs`
- Writable mounts: `/config`, `/customer`
- Storage: 128 MiB SLC NAND, UBIFS for writable partitions
- Network: `eth0` has `192.168.1.30/24`, but showed `NO-CARRIER` during capture
- Serial console: `/dev/cu.usbserial-0001`, `115200 8N1`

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

- [scripts/export_yolo26n_onnx.py](scripts/export_yolo26n_onnx.py) exports official `YOLO26n` ONNX variants and patches fixed `Resize` sizes for SGS.
- [scripts/sgs_i31_debug_convert.py](scripts/sgs_i31_debug_convert.py) reproduces the experimental I31 Debug conversion inside the SGS toolchain process.

## Next Step

Get the correct SGS IPU toolchain/runtime package for the IFLIEGEN target SoC, or vendor guidance for the correct `soc_version` and pywrapper combination. The current package reports `VERSION = '1.3.8_verified_26042315'`, defaults to SDK version `1`, and does not expose a loadable I31 runtime backend.

After a real `.img` is produced, run the existing IFLIEGEN DLA/IPU sample path before writing a new runtime.

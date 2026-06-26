# Sigmastar IFLIEGEN YOLO26n Bring-up

This repository tracks the local evidence and next steps for deploying `YOLO26n` on the Sigmastar IFLIEGEN board.

## Goal

Run `YOLO26n` on the board through the Sigmastar IPU path.

The shortest useful path is:

1. Confirm the board runtime and existing IPU examples.
2. Set up a clean cross-build workspace on `ssh neardws@192.168.31.211`.
3. Convert or validate the YOLO26n model with the SGS IPU Toolchain.
4. Run an existing IFLIEGEN IPU/DLA sample first.
5. Replace the sample model and postprocess with YOLO26n-specific pieces.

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

The second quick SSH probe reset during key exchange, so treat the server connection as usable but occasionally flaky.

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

## Next Step

Set up the build workspace on `192.168.31.211`, extract only the needed SDK, project, uClibc toolchain, and IPU toolchain there, then run the existing IFLIEGEN IPU/DLA demo before changing model code.

Do not start by writing a new runtime. The existing sample and MI/IPU pipeline are the shortest path to a working YOLO26n deployment.

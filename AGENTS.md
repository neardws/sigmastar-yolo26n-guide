# Agent Notes

## Objective

Deploy `YOLO26n` on the Sigmastar IFLIEGEN board and get it running.

Use the existing IFLIEGEN SDK/IPU path first. Do not build a new framework until the vendor sample path is proven insufficient.

## Ground Truth

- Workspace: `/Users/neardws/Documents/sigmastar`
- Git remote: `https://github.com/neardws/sigmastar.git`
- Board serial: `/dev/cu.usbserial-0001`, `115200 8N1`
- Board model: `IFLIEGEN`
- Kernel: `Linux 4.9.84`
- Userland route: uClibc-oriented, writable `/config` and `/customer`
- Build server: `ssh neardws@192.168.31.211`
- CoMake source page: `https://dev.comake.online/home/article/7055`

## Do First

1. Read `README.md` and `docs/board-baseline/2026-06-26-ifliegen-serial.md`.
2. Confirm Git status. Stage only intentional doc or source files; large vendor packages are currently local inputs, not repo content.
3. Use the build server for extraction and compilation.
4. Treat `YOLO26n` as the target model. Do not silently replace it with YOLOv8n; the CoMake YOLOv8n article is only the deployment pattern.

## Local Inputs

Use these first:

- `Ifliegen_ILSSV02C11/SourceCode/sdk-Ifliegen_ILSSV02C11.tar.gz`
- `Ifliegen_ILSSV02C11/SourceCode/project-Ifliegen_ILSSV02C11.tar.gz`
- `Ifliegen_ILSSV02C11/Tools/ToolChain/arm-linaro-linux-uclibcgnueabihf-9.1.0.tar.gz`
- `SGS_IPU_Toolchain_v1.3.8(1).tar.xz`

Known bad or suspect inputs:

- `Ifliegen_ILSSV02C11/Tools/ToolChain/gcc-linaro-9.1.0-2019.11-x86_64_arm-eabi.tar.gz`
- `Ifliegen_ILSSV02C11/Tools/ToolChain/gcc-linaro-9.1.0-2020.07-x86_64_arm-linux-gnueabihf.tar.gz`

Both failed `gzip -t`; do not use them until re-copied or replaced.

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

If SSH resets, retry once before changing assumptions; one probe succeeded and one later probe reset during key exchange.

## Deployment Plan

Stop at the first working rung:

1. Run the board's existing DLA/IPU demo without YOLO26n changes.
2. Validate a known bundled detection model from `project/board/ifliegen/dla_file/ipu_net/det/`.
3. Convert or obtain YOLO26n as an SGS offline model.
4. Validate the offline model with board-side simulator or the smallest available DLA/IPU sample.
5. Only then modify the camera pipeline or postprocess.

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
- The target `soc_version` for conversion is correct for IFLIEGEN; do not hard-code `PCUPID` unless the local toolchain/docs confirm it is valid for this board.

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

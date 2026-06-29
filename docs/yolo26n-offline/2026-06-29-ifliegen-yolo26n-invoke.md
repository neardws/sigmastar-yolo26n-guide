# 2026-06-29 IFLIEGEN YOLO26n Board Invoke

## Summary

The new SGS IPU Toolchain `26042818` output was transferred to the IFLIEGEN
board and executed through the board `mi_ipu` runtime.

This is the first successful board-side `MI_IPU_Invoke` for YOLO26n in this
repo.

## Board Access

The board was reached over LAN SSH:

```sh
ssh -i ~/.ssh/sigmastar_ifliegen_rsa \
  -o HostKeyAlgorithms=+ssh-rsa \
  -o PubkeyAcceptedAlgorithms=+ssh-rsa \
  root@192.168.31.240
```

The harmless login warning is still present:

```text
Could not chdir to home directory /home/root: No such file or directory
```

## Model

Server artifact:

```text
~/sigmastar-yolo26n/work/yolo26n_sgs26042818_one2one/yolo26n_640x640.img
```

Board artifact:

```text
/customer/yolo26n/yolo26n_640x640_i31_26042818.img
```

SHA256:

```text
c030f15351e6ddc28a233120c4abb249826ae20b4354038e86628fd09feeb5fe
```

The model reports:

```text
static.variable_buffer_size=1646592
static.offline_model_size=3670016
input_name=images input_size=614400 format=1 layout=0
output_name=output0 output_size=7200 format=5 layout=0
```

That means the runtime input is one `640x640` NV12 tensor and the output is
`[300,6]` FP32.

## Runner

Source:

```text
tools/yolo26n_offline_runner.c
```

Server binary:

```text
~/sigmastar-yolo26n/tools/bin/yolo26n_offline_runner_glibc230
```

Board binary:

```text
/customer/yolo26n/yolo26n_offline_runner_glibc230
```

SHA256:

```text
cd9507047911246625e65da07173ca0649cd231925aa929980fb66eda665f1c4
```

The runner only loads the model, copies one NV12 input into the IPU input
tensor, calls `MI_IPU_Invoke`, and writes `output0` as raw FP32 bytes.

## Input

Source image:

```text
~/sigmastar-yolo26n/.venv-yolo26/lib/python3.12/site-packages/ultralytics/assets/bus.jpg
```

The image was letterboxed from `810x1080` to `480x640`, with `left=80` and
`top=0`, then converted to NV12.

Board input:

```text
/customer/yolo26n/bus_640x640_nv12.bin
```

Size and SHA256:

```text
614400
63151f8c0856761da5fe5e3ba7877e379894a32ec43870aeb30942d289735213
```

## Board Command

```sh
cd /customer/yolo26n
LD_LIBRARY_PATH=/config/lib ./yolo26n_offline_runner_glibc230 \
  /customer/yolo26n/yolo26n_640x640_i31_26042818.img \
  /customer/yolo26n/bus_640x640_nv12.bin \
  /customer/yolo26n/yolo26n_output_bus.bin
```

## Board Output

```text
model=/customer/yolo26n/yolo26n_640x640_i31_26042818.img
input=/customer/yolo26n/bus_640x640_nv12.bin
output=/customer/yolo26n/yolo26n_output_bus.bin
mi_ipu_api=mi_ipu_version_1.000 header=v1.0.2
MI_IPU_GetOfflineModeStaticInfo ok
static.variable_buffer_size=1646592
static.offline_model_size=3670016
MI_SYS_Init ok
MI_IPU_CreateDevice ok
MI_IPU_CreateCHN ok
channel=0
MI_IPU_GetInOutTensorDesc ok
input_name=images input_size=614400 format=1 layout=0
output_name=output0 output_size=7200 format=5 layout=0
MI_IPU_GetInputTensors ok
MI_IPU_GetOutputTensors ok
MI_SYS_FlushInvCache(input) ok
MI_IPU_Invoke ok
wrote_output_bytes=7200
MI_IPU_PutInputTensors ok
MI_IPU_PutOutputTensors ok
MI_IPU_DestroyCHN ok
MI_IPU_DestroyDevice ok
MI_SYS_Exit ok
```

Output artifact:

```text
/customer/yolo26n/yolo26n_output_bus.bin
```

Size and SHA256:

```text
7200
7034ccdea793e73a4a3a41fcdd7c6ae800ad44c5c999e9f0e82f76d0ef931760
```

## Output Sanity Check

The board output was copied back to:

```text
~/sigmastar-yolo26n/work/yolo26n_sgs26042818_one2one/yolo26n_output_bus_board.bin
```

Interpreted as `float32[300,6]`:

```text
floats 1800 bytes 7200
finite True min -2.5964346 max 560.72998 nonzero 1457
```

Top rows by column 4 score:

```text
0 79.9402 136.887 555.038 448.934 0.948697 4.99314
1 108.601 238.672 221.296 535.165 0.923732 0
2 214.555 240.645 284.809 512.371 0.898766 0
3 477.295 231.482 560.455 521.759 0.848834 0
4 79.4908 327.6 118.213 520.136 0.574211 0
```

These values are consistent with the expected `bus.jpg` content after
letterboxing: class `5` is bus in COCO-style indexing, and class `0` is person.

## Result

The new `.img` is accepted by the current IFLIEGEN runtime and runs one offline
YOLO26n inference successfully. The previous blocker was the old toolchain's
`SGSI` model packaging, not the board IPU runtime itself.

Next useful step: add host-side decode and image-coordinate unletterboxing for
`yolo26n_output_bus.bin`, then compare against the PyTorch/ONNX reference.

# 2026-06-26 External Search and Options

## Summary

Public search did not find an `IG02` packer, `image-dev_model_convert.tar`, or
an OpenDLAModel package that matches IFLIEGEN/SSC8627.

The useful external evidence points in the same direction as the local scan:

- CoMake documentation says OpenDLAModel and the matching IPU SDK/toolchain are
  FAE-provided release contents.
- Public GitHub examples mostly use old `SGSI` style `.sim_sgsimg.img` outputs.
- Public board examples are useful later as YOLO runner/postprocess references,
  but they still call `MI_IPU_GetOfflineModeStaticInfo` and cannot bypass the
  current model-recognition failure.

## Search Coverage

Web/GitHub terms checked:

```text
image-dev_model_convert.tar
OpenDLAModel SGS_IPU_Toolchain
IG02 Model not recognized SGS offline model
I31.0.3_verified_25111209
SSC8627 IPU OpenDLA
ifliegen OpenDLAModel
ifliegen IG02
SSC8627 SGS_IPU_Toolchain
SSTAR_Dla_yolov8_det
yolov8s_y248_SSU938X_20230607_fixed.sim_sgsimg.img
SGS_IPU_SDK_v1.2.3 yolov5
SGS_IPU_SDK_vQ_0.1.0
site:gitee.com MI_IPU_GetOfflineModeStaticInfo yolov8
site:gitee.com SGS_IPU convert.sh
site:gitee.com OpenDLAModel
site:csdn.net SGS_IPU_Toolchain
site:csdn.net OpenDLAModel Sigmastar
site:csdn.net image-dev_model_convert.tar
site:dev.comake.online image-dev_model_convert.tar
CHIP_LIST pcupid OpenDLAModel
CHIP_LIST ifliegen
SSU938X sim_sgsimg
I31.0.5_verified_26012214
OpenDLAModel FAE Sigmastar
OpenDLAModel 网盘 Sigmastar
星宸 OpenDLAModel
星宸 SGS_IPU_Toolchain
星宸 MI_IPU_GetOfflineModeStaticInfo
KODO-SSC378-IPC
KODO-SSC378-CARDV
SSC378DE MI_IPU
SSC378DE OpenDLA
SSC378DE IG02
```

GitHub search found no public `image-dev_model_convert.tar`, no public
OpenDLAModel release, and no public `IG02` packer. The only direct hit for
`image-dev_model_convert.tar` was this private repo after our documentation was
pushed.

Follow-up Chinese/community searches mostly found CoMake documentation or
article reposts of the same flow. They confirm the public YOLOv8 example uses
`image-dev_model_convert.tar`, `OpenDLAModel`, and a board-specific `CHIP_LIST`
such as `pcupid`; they did not expose an IFLIEGEN/SSC8627 mapping or an `IG02`
packer.

Additional forum/community searches did not find a downloadable conversion
package. A Gitee search surfaced `KODO-SSC378-IPC` / `KODO-SSC378-CARDV`, but
direct Git access requested credentials from this machine, so no public model
conversion files could be inspected there. Treat that as a possible vendor SDK
lead, not evidence of an available OpenDLA package.

## Public Documentation

Primary docs:

- <https://doc.comake.online/SGS_IPU_Toolchain_25111209-S21_zh/module/OpenDLA/OpenDLA.html>
- <https://doc.comake.online/SGS_IPU_Toolchain_25111209-S21_zh/module/OpenDLA/Readme_yolov8.html>

Relevant points:

- OpenDLAModel contains ONNX models, input configs, preprocessing scripts, and
  `convert.sh`.
- The expected customer release layout includes `IPU_SDK_Release/docker`,
  `IPU_SDK_Release/SGS_IPU_Toolchain`, and `OpenDLAModel`.
- The docs explicitly say deployment tools are provided by FAE.
- YOLOv8 conversion expects `image-dev_model_convert.tar` contents and runs
  inside SGS Docker.
- `CHIP_LIST` must match the board platform, otherwise the model cannot run.
- Public chip support tables include `iford`, `ifado`, `pcupid`, `maruko`,
  `opera`, etc., but not `ifliegen`.

This makes guessing `CHIP_LIST` a bad use of time. The missing item is still the
vendor mapping/package for IFLIEGEN/SSC8627.

The public `pcupid`/SSU938X YOLOv8 flow is not directly portable to this board.
It is useful as process evidence only: set the correct board `CHIP_LIST`, run
the matching OpenDLAModel conversion script, then validate the `.img` on the
target runtime. It does not answer what `CHIP_LIST` should be for IFLIEGEN, and
it does not provide the `IG02` packer needed by the current board runtime.

## Other Community Findings

### OpenIPC / SSC378DE

Public OpenIPC repositories mention `ssc378de` as a SigmaStar SoC model, for
example in firmware build configs. GitHub searches for `ssc378de` plus
`mi_ipu`, `OpenDLA`, `SGS_IPU`, or `IG02` did not find a model conversion path.

This is useful only as SoC-family context. OpenIPC does not appear to publish
the SigmaStar IPU/OpenDLA conversion tooling needed for this task.

### Gitee KODO SDK Lead

Search results mention KODO SSC378 SDK repositories:

```text
KODO-SSC378-IPC
KODO-SSC378-CARDV
```

They may be adjacent to the user's `SSC8627`/SSC378 family, but Git access
requested credentials and no public `OpenDLAModel`, `image-dev_model_convert`,
`IG02`, or `MI_IPU` conversion files were confirmed. If access becomes
available, check those packages for:

```text
OpenDLAModel/
image-dev_model_convert.tar
SGS_IPU_Toolchain/
convert.sh
IG02
I31.0.*
```

## GitHub Findings

### `ortegahz/sgs-ipu-demo`

Repo:

```text
https://github.com/ortegahz/sgs-ipu-demo
```

Useful evidence:

- Uses `SGS_IPU_SDK_v1.2.3` and `SGS_IPU_SDK_vQ_0.1.0`.
- Converts ONNX through `ConvertTool.py`, `calibrator.py`, and `compiler.py`.
- Outputs files named like `*_fixed.sim_sgsimg.img`.

This matches the `SGSI` route, not IFLIEGEN's `IG02` route. It is useful as a
conversion-command reference only.

### `aaron201912/Opera_Demo`

Repo:

```text
https://github.com/aaron201912/Opera_Demo
```

Useful evidence:

- Has `SSTAR_Dla_yolov8_det`, a board-side YOLOv8 detector sample.
- Example model name is
  `yolov8s_y248_SSU938X_20230607_fixed.sim_sgsimg.img`.
- The sample loads a model by first calling:

```text
MI_IPU_GetOfflineModeStaticInfo
MI_IPU_CreateDevice
MI_IPU_CreateCHN
MI_IPU_GetInOutTensorDesc
MI_IPU_Invoke
```

This is useful after YOLO26n passes model recognition. It cannot bypass the
current `SGSI` rejection because it uses the same loader gate.

### `shenmi175/YOLO-Model-Test`

Repo:

```text
https://github.com/shenmi175/YOLO-Model-Test
```

Useful evidence:

- Contains an `ifackel` YOLOv8 board sample under
  `example/detect_yolov8_panda`.
- The load function calls `MI_IPU_GetOfflineModeStaticInfo`, then
  `MI_IPU_CreateCHN`, then inference uses `MI_IPU_Invoke`.

This is another runner/postprocess reference, not a packaging solution.

## Options

### 1. Ask for the matching IFLIEGEN/SSC8627 OpenDLA package

Best path. Request:

```text
image-dev_model_convert.tar or OpenDLAModel
matching SGS_IPU_Toolchain that emits IG02/I31
correct CHIP_LIST for IFLIEGEN/SSC8627
runtime target version, e.g. I31.0.3 or I31.0.5
```

This is the only clean path to an IPU-deployed YOLO26n model with the current
board runtime.

### 2. Probe the Maruko `SGSI` runtime without installing it

Possible but experimental. The Maruko package has an `SGSI` runtime that may
parse our current `SGSI` YOLO26n image. Test only with:

```sh
LD_LIBRARY_PATH=/customer/yolo26n/maruko_sgsi_runtime:/config/lib \
  ./ipu_model_probe_glibc230 /customer/yolo26n/yolo26n_640x640.img
```

Do not copy it into `/config/lib`. This can tell us whether the generated
`SGSI` image is internally sane, but it is not a reliable deployment path for
IFLIEGEN/SSC8627.

### 3. Reuse public YOLOv8 runner code after model recognition passes

Do this later, not now. `Opera_Demo` is the smallest useful reference for:

- image folder/single image input;
- RGB/NV12 buffer fill;
- `MI_IPU_Invoke`;
- YOLO-style decode and NMS.

It still requires a board-accepted model first.

### 4. CPU fallback

Only if IPU deployment is no longer required. It would avoid the `IG02` package
problem, but it changes the goal and is likely slow on this board. Keep it as a
last-resort demo path, not the main plan.

## Stop Doing

- Do not spend more time trying `SGSI` images with IFLIEGEN `libmi_ipu.so`; the
  runtime rejects the magic before model/channel setup.
- Do not rewrite only the first four bytes from `SGSI` to `IG02`; the container
  layouts differ.
- Do not write the final offline runner until the model passes
  `MI_IPU_GetOfflineModeStaticInfo`.

## Next Check

Once serial is readable again, run the one-command Maruko runtime probe. If it
does not reach tensor descriptors, stop that path and wait for the vendor
`IG02` conversion package.

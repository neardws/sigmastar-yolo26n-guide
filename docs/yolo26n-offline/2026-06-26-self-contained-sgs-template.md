# 2026-06-26 Self-contained SGS Template Attempt

## Scope

Tried the smallest replacement for the missing OpenDLAModel wrapper: local config, local preprocessing script, and direct calls into `SGS_IPU_Toolchain_v1.3.8`.

No board runner was written in this step.

## Files Added

- `configs/yolo26n/input_config_nv12.ini`
- `scripts/yolo26n_preprocess.py`
- `scripts/yolo26n_sgs_convert.sh`

The wrapper runs inside the existing server Docker image `sigmastar-sgs-py37:local` and calls:

1. `DumpDebug/show_sdk_info.py`
2. `Scripts/ConvertTool/ConvertTool.py onnx`
3. `Scripts/calibrator/calibrator.py`
4. `Scripts/calibrator/compiler.py`

## Server Command

```bash
cd ~/sigmastar-yolo26n
bash scripts/yolo26n_sgs_convert.sh
```

The script copies the ONNX into `~/sigmastar-yolo26n/work/yolo26n_sgs/` before conversion because `ConvertTool.py` writes a sibling `*_refine.onnx`.

## Inputs

| File | SHA256 |
| --- | --- |
| `artifacts/yolo26n/yolo26n_raw_resize_sizes_sgs.onnx` | `c7e8f56ab0aa459a24a19c66eaa9a9ece554f3fd49a968e1e468d16bf9635189` |
| `work/yolo26n_sgs/yolo26n_raw_resize_sizes_sgs.onnx` | `c7e8f56ab0aa459a24a19c66eaa9a9ece554f3fd49a968e1e468d16bf9635189` |

Toolchain version:

```text
1.3.8_verified_26042315
```

Original preprocess check inside the SGS Docker image:

```text
(1, 3, 640, 640) float32 0.0 1.0
```

## Result

The first conversion step failed before `yolo26n_float.sim` was created.

Server logs:

- `~/sigmastar-yolo26n/logs/yolo26n_sgs/show_sdk_info.log`
- `~/sigmastar-yolo26n/logs/yolo26n_sgs/onnx_to_float.log`

Key failure:

```text
Exception: the first and second dimension of the left operand are greater than 1 is not supported!
```

The stack shows the failure in:

```text
Scripts/ConvertTool/mace/python/tools/sgs_onnx/SGSModel_transform_onnx.py
split_MatMul
```

No files were produced:

- `work/yolo26n_sgs/yolo26n_float.sim`
- `work/yolo26n_sgs/yolo26n_fixed.sim`
- `work/yolo26n_sgs/yolo26n_640x640.img`

## Conclusion

The self-contained template works as a reproducible entry point, but this toolchain still treats `--soc_version SSC8627` as the default SDK version `1` path. That path cannot convert YOLO26n's attention `MatMul`.

## Internal Version Probe

The toolchain contains these internal SDK-version names in `convert_util.py`:

| Internal version | Public hint from toolchain |
| --- | --- |
| `1` | `I6E/IPU100` |
| `Q_0` | `M6/IPU200M` |
| `S6` | `I7/IPU260` |
| `S2` | `M6P/IPU220` |
| `S1` | `I6C/IPU201` |
| `S3` | `P5/IPU230` |
| `S31` | `I6F/IPU231` |
| `L10` | `I6DC/IPU410` |
| `S02` | `I6D/IPU202` |
| `S03` | `P3P/IPU203` |
| `I60` | `I6CP/IPU360` |
| `S21` | `J1/IPU221` |
| `I31` | `I6G/IPU331` |
| `M60` | `M8/IPU560` |
| `L11` | `H1/IPU411` |
| `S05` | `P3E/IPU205` |
| `M70` | `P6/IPU570` |

Server-only probe logs:

- `~/sigmastar-yolo26n/logs/yolo26n_version_probe/summary.tsv`
- `~/sigmastar-yolo26n/logs/yolo26n_version_probe/*.log`

Probe result:

- `default`, `1.3.8_verified_26042315`, and `Q_0.0.0` all reach the YOLO26n `MatMul` limitation.
- `S6`, `S2`, `S1`, `S3`, `S31`, `L10`, `S02`, `S03`, `I60`, `S21`, `I31.*`, `M60`, `L11`, `S05`, and `M70` fail earlier in the non-default schema/runtime path:

```text
AttributeError: module 'calibrator_custom.third_party.tflite1_14.Buffer' has no attribute 'BufferAddSize'
```

No forced version produced `out_float.sim`.

## Board Runtime Tie-in

The live board reports:

- IPU lib/driver version: `v1.0.7`
- Kernel log chip hint: `chipidx 18, revision 1`
- Module build: `project_commit.e011565 sdk_commit.d0b70b1 sdklinux_commit.f3e02de build_time.2026-04-09_18-22-02`
- `libmi_ipu.so` contains: `Model version: %s doesn't match this platform`

See [../board-baseline/2026-06-26-ifliegen-ipu-runtime.md](../board-baseline/2026-06-26-ifliegen-ipu-runtime.md).

## Follow-up: Head-split Fix

The old route can produce a server-side `.img` after rewriting YOLO26n's 2-head 4D attention `MatMul` nodes into per-head 3D `MatMul` nodes.

See [2026-06-26-headsplit-sgs-img.md](2026-06-26-headsplit-sgs-img.md).

Do not write the board-side offline runner until the existing IFLIEGEN DLA/IPU sample path confirms that the board accepts the generated `.img`.

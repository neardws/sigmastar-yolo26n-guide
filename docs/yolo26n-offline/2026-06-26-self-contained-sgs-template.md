# 2026-06-26 Self-contained SGS Template Attempt

## Scope

Tried the smallest replacement for the missing OpenDLAModel wrapper: local config, local preprocessing script, and direct calls into `SGS_IPU_Toolchain_v1.3.8`.

No board runner was written because the conversion did not produce a deployable `.img`.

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

Preprocess check inside the SGS Docker image:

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

Next useful action is still to get the SSC8627 internal version/runtime mapping or a matching OpenDLA/Toolchain package. Do not write the board-side offline runner until a real `.img` exists.

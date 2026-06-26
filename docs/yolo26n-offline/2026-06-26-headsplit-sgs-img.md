# 2026-06-26 YOLO26n Head-split SGS Image

## Summary

The old SGS route now produces a YOLO26n offline `.img` on the server.

The blocker was not the whole model. It was four YOLO26n attention `MatMul` nodes with a 2-head shape such as `[1, 2, 400, 32] x [1, 2, 32, 400]`. The old converter only accepts this path when the first two dimensions of the left input are both `1`.

The fix is to split each 2-head 4D `MatMul` into two 1-head 3D `MatMul` nodes and concatenate the results back. This keeps the same tensor shape for the rest of the graph and uses the converter's existing 3D `MatMul` support.

## Code Changes

- `scripts/export_yolo26n_onnx.py` now also writes `yolo26n_raw_resize_sizes_sgs_headsplit.onnx`.
- `scripts/yolo26n_preprocess.py` now returns NHWC `[1, 640, 640, 3]`, matching the generated float sim input.
- `scripts/yolo26n_sgs_convert.sh` now uses the head-split ONNX by default.
- The conversion wrapper runs ONNX to float and float to fixed inside Docker, then runs `sgs_compiler` and `pack_tool` on the host because those tools are 32-bit i386 binaries and need the host's `/lib/ld-linux.so.2`.

## Command

```bash
cd ~/sigmastar-yolo26n
WORK_DIR=/work/work/yolo26n_headsplit3 \
LOG_DIR=/work/logs/yolo26n_headsplit3 \
bash scripts/yolo26n_sgs_convert.sh
```

Normal default use can omit `WORK_DIR` and `LOG_DIR`.

## Result

Toolchain version:

```text
1.3.8_verified_26042315
```

Artifacts remain on the server and are not committed to Git.

| Artifact | Size | SHA256 |
| --- | ---: | --- |
| `artifacts/yolo26n/yolo26n_raw_resize_sizes_sgs_headsplit.onnx` | `9.5M` | `0c3b4655801d8dfacda49c1d3ef689310dea491ecfbba9412a45719c6800bb6f` |
| `work/yolo26n_headsplit3/yolo26n_float.sim` | `9.7M` | `deab674f2e566eee29c609bfac84edf0d37e250b2afbee5a46d0580f669f0e24` |
| `work/yolo26n_headsplit3/yolo26n_fixed.sim` | `3.0M` | `bc4388d1bbe6c83d22e72b96fc6c42a3b3e6b47f65073972a463fdce3e15160c` |
| `work/yolo26n_headsplit3/yolo26n_640x640.img` | `12M` | `5eeb7af3c8935b036d0bb7e0b8dd6bb8a0cc5506dcab42e397b9be2290591aa1` |

Logs:

- `~/sigmastar-yolo26n/logs/yolo26n_headsplit3/onnx_to_float.log`
- `~/sigmastar-yolo26n/logs/yolo26n_headsplit3/float_to_fixed.log`
- `~/sigmastar-yolo26n/logs/yolo26n_headsplit3/fixed_to_img.log`
- `~/sigmastar-yolo26n/logs/yolo26n_headsplit3/checksums.txt`

## Current Boundary

This is a server-side conversion success only. The `.img` has not yet been loaded by the board runtime.

Next step: deploy `yolo26n_640x640.img` to the board and validate it through the existing IFLIEGEN DLA/IPU sample path before writing a custom offline runner.


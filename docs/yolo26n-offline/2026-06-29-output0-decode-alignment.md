# 2026-06-29 YOLO26n Output0 Decode Alignment

## Summary

Decoded the board `output0 [300,6]` tensor, reversed the `640x640` letterbox
back to the original `bus.jpg` coordinates, and compared it with ONNX and
PyTorch references.

Result: the board output aligns with both references. At `conf >= 0.25`, all
three paths produce 5 detections with no class mismatches.

## Command

Run on the build server:

```sh
cd ~/sigmastar-yolo26n
. .venv-yolo26/bin/activate
python scripts/compare_yolo26n_board_output.py \
  --board-output work/yolo26n_sgs26042818_one2one/yolo26n_output_bus_board.bin \
  --image .venv-yolo26/lib/python3.12/site-packages/ultralytics/assets/bus.jpg \
  --onnx artifacts/yolo26n/yolo26n.onnx \
  --weights artifacts/yolo26n/yolo26n.pt \
  --conf 0.25 \
  --limit 10 > work/yolo26n_sgs26042818_one2one/yolo26n_output_alignment.md
```

The PyTorch runtime prints a CUDA-driver warning on this server, but the command
uses CPU inference and completed successfully.

## Letterbox

```text
image_shape=810x1080 imgsz=640
letterbox_scale=0.592592593 pad_left=80 pad_top=0
conf_threshold=0.25
detections board=5 onnx=5 pytorch=5
```

The board and ONNX tensors are in `640x640` letterboxed coordinates. The script
maps them back with:

```text
x_original = (x_letterboxed - 80) / 0.592592593
y_original = y_letterboxed / 0.592592593
```

Coordinates are clipped to the original `810x1080` image bounds.

## Alignment Summary

```text
board_vs_onnx: pairs=5 max_box_px=8.340 mean_box_px=2.258 max_score=0.048955 class_mismatch=0
board_vs_pytorch_iou_matched: pairs=5 max_box_px=7.633 mean_box_px=1.972 max_score=0.039710 class_mismatch=0
```

ONNX is compared row-by-row because the exported end-to-end ONNX output order
matches the board output. PyTorch detections are matched by same-class maximum
IoU because the two person detections are ordered differently.

## Board Decoded Detections

Original-image coordinates:

| row | x1 | y1 | x2 | y2 | score | class | raw_class |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 0.000 | 230.997 | 801.626 | 757.575 | 0.948697 | 5 | 4.993144 |
| 1 | 48.264 | 402.759 | 238.437 | 903.091 | 0.923732 | 0 | 0.000000 |
| 2 | 227.062 | 406.088 | 345.615 | 864.627 | 0.898766 | 0 | 0.000000 |
| 3 | 670.435 | 390.626 | 810.000 | 880.468 | 0.848834 | 0 | 0.000000 |
| 4 | 0.000 | 552.825 | 64.484 | 877.729 | 0.574211 | 0 | 0.000000 |

COCO-style classes: `5` is bus, `0` is person.

## Paired Deltas

| idx | cls | board_score | onnx_dxy_max | onnx_dscore | torch_row | torch_iou | torch_dxy_max | torch_dscore |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 5 | 0.948697 | 8.340 | 0.023352 | 0 | 0.990474 | 4.469 | 0.025051 |
| 1 | 0 | 0.923732 | 4.011 | 0.008588 | 2 | 0.985344 | 3.439 | 0.018272 |
| 2 | 0 | 0.898766 | 3.999 | 0.000375 | 1 | 0.952607 | 4.593 | 0.013846 |
| 3 | 0 | 0.848834 | 1.819 | 0.011396 | 3 | 0.992043 | 1.484 | 0.021255 |
| 4 | 0 | 0.574211 | 3.702 | 0.048955 | 4 | 0.895666 | 7.633 | 0.039710 |

## Artifacts

Server-only generated report:

```text
~/sigmastar-yolo26n/work/yolo26n_sgs26042818_one2one/yolo26n_output_alignment.md
```

The board output remains server/board-only and is not committed:

```text
~/sigmastar-yolo26n/work/yolo26n_sgs26042818_one2one/yolo26n_output_bus_board.bin
/customer/yolo26n/yolo26n_output_bus.bin
```

## Result

The new toolchain's `IG02` model not only loads and invokes on IFLIEGEN, its
decoded detections match the exported ONNX and PyTorch references within the
expected quantized-runtime tolerance.

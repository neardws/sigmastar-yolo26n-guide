# 2026-06-29 YOLO26n Performance And Visual Results

Superseded by
[2026-06-29-yolo26n-evaluation-suite.md](2026-06-29-yolo26n-evaluation-suite.md).
This page records the earlier `100+10` first-pass performance check. The shared
PNG files under `figures/` now reflect the formal layered evaluation suite.

## Summary

Measured the working YOLO26n `IG02` model on the IFLIEGEN board with a pure
offline IPU invoke benchmark, then generated quantitative and visual results.

This test measures only the already validated offline path:

```text
NV12 input tensor -> MI_IPU_Invoke -> output0 [300,6]
```

It does not include camera, SCL, display, RTSP, overlay, image file decoding, or
network transfer.

## Command

Board command:

```sh
cd /customer/yolo26n
LD_LIBRARY_PATH=/config/lib ./yolo26n_offline_runner_glibc230 \
  yolo26n_640x640_i31_26042818.img \
  bus_640x640_nv12.bin \
  yolo26n_perf_output.bin \
  100 10
```

The final two arguments are:

```text
LOOPS=100
WARMUP=10
```

Server log:

```text
~/sigmastar-yolo26n/work/yolo26n_sgs26042818_one2one/yolo26n_perf_100x10.log
```

## Quantitative Results

| Metric | Result |
| --- | ---: |
| Measured IPU invokes | 100 |
| Warmup invokes | 10 |
| Mean invoke latency | 19.096 ms |
| P95 invoke latency | 19.762 ms |
| Min invoke latency | 18.394 ms |
| Max invoke latency | 23.495 ms |
| FPS from mean invoke latency | 52.37 |
| Board detections at `conf >= 0.25` | 5 |
| ONNX detections at `conf >= 0.25` | 5 |
| PyTorch detections at `conf >= 0.25` | 5 |
| Board vs ONNX max box delta | 8.340 px |
| Board vs ONNX mean box delta | 2.258 px |
| Board vs PyTorch max box delta | 7.633 px |
| Board vs PyTorch mean box delta | 1.972 px |
| Class mismatches | 0 |

Runner output summary:

```text
perf loops=100 warmup=10 min_us=18394 mean_us=19096.41 max_us=23495 fps=52.37
```

Output checksum:

```text
7034ccdea793e73a4a3a41fcdd7c6ae800ad44c5c999e9f0e82f76d0ef931760  yolo26n_perf_output.bin
```

The checksum matches the earlier single-invoke board output.

## Visual Results

Detection overlay:

![YOLO26n board detections](figures/2026-06-29-yolo26n_detection_overlay.png)

Latency distribution:

![YOLO26n invoke latency distribution](figures/2026-06-29-yolo26n_latency_distribution.png)

## Visualization Inputs

Generated with:

```sh
cd ~/sigmastar-yolo26n
. .venv-yolo26/bin/activate
python scripts/make_yolo26n_result_visuals.py \
  --perf-log work/yolo26n_sgs26042818_one2one/yolo26n_perf_100x10.log \
  --board-output work/yolo26n_sgs26042818_one2one/yolo26n_output_bus_board.bin \
  --image .venv-yolo26/lib/python3.12/site-packages/ultralytics/assets/bus.jpg \
  --onnx artifacts/yolo26n/yolo26n.onnx \
  --weights artifacts/yolo26n/yolo26n.pt \
  --out-dir work/yolo26n_sgs26042818_one2one/visuals \
  --conf 0.25
```

The PyTorch reference run prints a CUDA-driver warning on the server, but the
script forces CPU inference and completed successfully.

Committed visual checksums:

```text
5f0605afc2f1b0fdb95320c4d75deedee793b30e5f6172ce19ff494b76072ee5  figures/2026-06-29-yolo26n_detection_overlay.png
2fe89163895795cabf5f38e127c82050e4b7bae65f49cf9966482f04df6e316a  figures/2026-06-29-yolo26n_latency_distribution.png
```

## Result

The current YOLO26n offline board path is both functionally correct on the
`bus.jpg` smoke image and fast enough to exceed 50 pure-IPU invokes per second.
End-to-end camera FPS still needs a separate pipeline benchmark.

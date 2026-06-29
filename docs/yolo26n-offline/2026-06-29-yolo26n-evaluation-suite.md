# 2026-06-29 YOLO26n Layered Evaluation Suite

## Summary

This run upgrades the YOLO26n board validation from a single-image smoke test
and a 100-invoke latency check into a layered offline evaluation:

- deployment and runtime resource usage
- board invoke latency and stability
- `bus.jpg` Board / ONNX / PyTorch conversion fidelity
- COCO val2017 subset accuracy with Ground Truth
- quantitative tables plus PNG visualizations

The scope is still offline IPU inference only:

```text
NV12 input tensor -> MI_IPU_Invoke -> output0 [300,6]
```

Camera input, SCL integration, display, overlay, RTSP, and end-to-end camera FPS
are not included in this run.

## Artifacts

Server-only data and large outputs:

```text
~/sigmastar-yolo26n/data/coco2017/
~/sigmastar-yolo26n/work/yolo26n_eval/
```

Repository outputs:

- [scripts/evaluate_yolo26n_coco_subset.py](../../scripts/evaluate_yolo26n_coco_subset.py)
- [scripts/make_yolo26n_result_visuals.py](../../scripts/make_yolo26n_result_visuals.py)
- [tools/yolo26n_offline_runner.c](../../tools/yolo26n_offline_runner.c)
- [figures/2026-06-29-yolo26n_detection_overlay.png](figures/2026-06-29-yolo26n_detection_overlay.png)
- [figures/2026-06-29-yolo26n_latency_distribution.png](figures/2026-06-29-yolo26n_latency_distribution.png)
- [figures/2026-06-29-yolo26n_latency_timeline.png](figures/2026-06-29-yolo26n_latency_timeline.png)
- [figures/2026-06-29-yolo26n_latency_boxplot.png](figures/2026-06-29-yolo26n_latency_boxplot.png)
- [figures/2026-06-29-yolo26n_resource_profile.png](figures/2026-06-29-yolo26n_resource_profile.png)
- [figures/2026-06-29-yolo26n_coco_ap.png](figures/2026-06-29-yolo26n_coco_ap.png)
- [figures/2026-06-29-yolo26n_coco_error_examples.png](figures/2026-06-29-yolo26n_coco_error_examples.png)

Large vendor packages, COCO images, annotations, model files, and board output
bins are intentionally not committed.

## Resource Usage

The board runner now prints parseable `resource` rows at fixed stages:

- `start`
- `after_device`
- `after_channel`
- `after_desc`
- `after_tensors`
- `after_perf`
- `before_cleanup`

Deployment footprint:

| Item | Bytes | Human size | Notes |
| --- | ---: | ---: | --- |
| YOLO26n offline model | 3,670,016 | 3.50 MiB | `yolo26n_640x640.img`; also reported by `static.offline_model_size` |
| Board runner | 22,312 | 21.8 KiB | `yolo26n_offline_runner_glibc230` |
| Temporary NV12 input | 614,400 | 600 KiB | overwritten per image during COCO eval |
| Temporary output tensor | 7,200 | 7.0 KiB | overwritten per image during COCO eval |

Runtime buffers:

| Buffer | Bytes | Human size |
| --- | ---: | ---: |
| `variable_buffer_size` | 1,646,592 | 1.57 MiB |
| Input tensor buffer | 614,400 | 600 KiB |
| Output tensor buffer | 7,200 | 7.0 KiB |
| Runtime tensor/buffer total | 2,268,192 | 2.16 MiB |

Observed process and system memory:

| Run | Start RSS | Peak RSS | Start MemAvailable | After-perf MemAvailable | Delta |
| --- | ---: | ---: | ---: | ---: | ---: |
| short1 `1000+100` | 1,216 KiB | 1,332 KiB | 23,364 KiB | 23,236 KiB | -128 KiB |
| short2 `1000+100` | 1,268 KiB | 1,384 KiB | 23,360 KiB | 23,188 KiB | -172 KiB |
| short3 `1000+100` | 1,216 KiB | 1,332 KiB | 23,336 KiB | 23,208 KiB | -128 KiB |
| long `10000+100` | 1,216 KiB | 1,332 KiB | 23,320 KiB | 23,160 KiB | -160 KiB |

The RSS number is only an approximate process view; the IPU runtime also uses
driver/runtime allocations that are better represented by the model static
buffer fields.

![YOLO26n board resource profile](figures/2026-06-29-yolo26n_resource_profile.png)

## Latency And Stability

Formal board performance now uses three short measured groups and one longer
stability group:

- short groups: `1000` measured invokes plus `100` warmup invokes
- long group: `10000` measured invokes plus `100` warmup invokes

| Run | Samples | Min ms | Mean ms | Median ms | P90 ms | P95 ms | P99 ms | Max ms | Std ms | FPS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| short1 | 1,000 | 18.366 | 19.199 | 19.111 | 19.683 | 20.125 | 24.669 | 25.739 | 0.935 | 52.09 |
| short2 | 1,000 | 18.339 | 19.184 | 19.099 | 19.664 | 20.124 | 23.633 | 25.992 | 0.898 | 52.13 |
| short3 | 1,000 | 18.349 | 19.112 | 19.105 | 19.658 | 19.837 | 21.226 | 24.138 | 0.648 | 52.32 |
| long | 10,000 | 18.343 | 19.172 | 19.094 | 19.689 | 20.091 | 23.758 | 27.518 | 0.860 | 52.16 |

The three short-run means span `0.087 ms`, about `0.45%` of their average. The
long run mean is within `0.007 ms` of the short-run average.

![YOLO26n latency distribution](figures/2026-06-29-yolo26n_latency_distribution.png)

![YOLO26n latency timeline](figures/2026-06-29-yolo26n_latency_timeline.png)

![YOLO26n latency boxplot](figures/2026-06-29-yolo26n_latency_boxplot.png)

## Single-Image Fidelity Check

The fixed `bus.jpg` check should be treated as conversion and quantization
fidelity, not model accuracy. It confirms that the board `output0 [300,6]`
decode and reverse-letterbox logic agree with the ONNX and PyTorch references
on one known image.

At `conf >= 0.25`:

| Path | Detections | Notes |
| --- | ---: | --- |
| Board | 5 | IPU offline model on IFLIEGEN |
| ONNX | 5 | same exported YOLO26n graph |
| PyTorch | 5 | original `yolo26n.pt` reference |

All three paths produce the same detection count and no class mismatches on this
image. This is useful for checking the conversion path, but it does not measure
dataset-level accuracy because there is no Ground Truth comparison for this
single image.

![YOLO26n board detections on bus.jpg](figures/2026-06-29-yolo26n_detection_overlay.png)

## COCO Ground Truth Accuracy

The dataset benchmark uses COCO val2017 images and official annotations. The
subset selection is deterministic:

```text
seed = 8627
only images with non-crowd detection annotations
```

Runs performed:

- `N=5` smoke to verify the full Board / ONNX / PyTorch JSON pipeline
- `N=100` validation pass
- `N=500` formal small benchmark

Each image is letterboxed to `640x640`, converted to NV12 on the server, copied
over the board SSH stream into one temporary board input, and overwritten for
the next image. The board output tensor is streamed back and decoded into COCO
detection JSON. ONNX and PyTorch references are evaluated on the same image IDs.

Metrics use standard COCO bbox evaluation:

- [COCO detection eval](https://cocodataset.org/#detection-eval)
- [COCO val2017 download](https://cocodataset.org/#download)
- [Ultralytics benchmark mode](https://docs.ultralytics.com/modes/benchmark/) is
  kept as export-format and performance context; board IPU performance is based
  on the measured board runs above.

### N=100 Validation

| Path | AP | AP50 | AP75 | AP-small | AP-medium | AP-large |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Board | 0.4247 | 0.5710 | 0.4763 | 0.2523 | 0.4653 | 0.6619 |
| ONNX | 0.4389 | 0.5848 | 0.4834 | 0.2732 | 0.4839 | 0.6843 |
| PyTorch | 0.4415 | 0.5919 | 0.4876 | 0.2739 | 0.4802 | 0.6860 |

### N=500 Formal Small Benchmark

| Path | AP | AP50 | AP75 | AP-small | AP-medium | AP-large |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Board | 0.4098 | 0.5579 | 0.4542 | 0.2084 | 0.4538 | 0.5952 |
| ONNX | 0.4292 | 0.5773 | 0.4717 | 0.2421 | 0.4691 | 0.6277 |
| PyTorch | 0.4254 | 0.5748 | 0.4645 | 0.2366 | 0.4642 | 0.6335 |

Board deltas on `N=500`:

| Comparison | AP | AP50 | AP75 |
| --- | ---: | ---: | ---: |
| Board - PyTorch | -0.0157 | -0.0170 | -0.0103 |
| Board - ONNX | -0.0195 | -0.0195 | -0.0176 |

The board path is close to the two references, but not identical. The remaining
gap is now measurable with Ground Truth and should be treated as the conversion,
quantization, preprocessing, and runtime numeric difference budget.

![YOLO26n COCO AP comparison](figures/2026-06-29-yolo26n_coco_ap.png)

The error montage shows high-error examples from the board path. Solid blue
boxes are board detections; dashed gold boxes are COCO Ground Truth boxes.

![YOLO26n COCO error examples](figures/2026-06-29-yolo26n_coco_error_examples.png)

## Commands

Runner smoke and performance shape:

```sh
cd /customer/yolo26n
LD_LIBRARY_PATH=/config/lib ./yolo26n_offline_runner_glibc230 \
  yolo26n_640x640_i31_26042818.img \
  bus_640x640_nv12.bin \
  yolo26n_perf_output.bin \
  1000 100
```

COCO evaluation on the server:

```sh
cd ~/sigmastar-yolo26n
. .venv-yolo26/bin/activate
python scripts/evaluate_yolo26n_coco_subset.py \
  --data-dir data/coco2017 \
  --out-dir work/yolo26n_eval/coco_n500 \
  --onnx artifacts/yolo26n/yolo26n.onnx \
  --weights artifacts/yolo26n/yolo26n.pt \
  --n 500 \
  --seed 8627
```

Visualization render:

```sh
python scripts/make_yolo26n_result_visuals.py \
  --perf-log work/yolo26n_eval/perf/yolo26n_perf_long.log \
  --perf-logs \
    work/yolo26n_eval/perf/yolo26n_perf_short1.log \
    work/yolo26n_eval/perf/yolo26n_perf_short2.log \
    work/yolo26n_eval/perf/yolo26n_perf_short3.log \
    work/yolo26n_eval/perf/yolo26n_perf_long.log \
  --board-output work/yolo26n_sgs26042818_one2one/yolo26n_output_bus_board.bin \
  --image .venv-yolo26/lib/python3.12/site-packages/ultralytics/assets/bus.jpg \
  --onnx artifacts/yolo26n/yolo26n.onnx \
  --weights artifacts/yolo26n/yolo26n.pt \
  --metrics-json work/yolo26n_eval/coco_n500/metrics.json \
  --error-examples work/yolo26n_eval/coco_n500/board_error_examples.json \
  --out-dir work/yolo26n_eval/visuals \
  --conf 0.25
```

## Regression Checks

Required local checks for this evaluation suite:

```sh
python3 scripts/compare_yolo26n_board_output.py --self-test
python3 scripts/make_yolo26n_result_visuals.py --self-test
python3 scripts/evaluate_yolo26n_coco_subset.py --self-test
```

Required board-side checks:

- old single-invoke usage still runs
- `3 1` smoke prints latency and resource rows
- `1000 100` completes and keeps the output checksum stable

Board runner binary checksum:

```text
e8f8ac87db5acc36ffae952020625bed7746161addd2a516c1d38c8c02617575  yolo26n_offline_runner_glibc230
```

Output checksum across performance runs:

```text
7034ccdea793e73a4a3a41fcdd7c6ae800ad44c5c999e9f0e82f76d0ef931760
```

## Result

The current board path is now evaluated at three levels:

- single-image fidelity: Board / ONNX / PyTorch all decode to 5 detections on
  `bus.jpg`
- dataset accuracy: Board reaches `0.4098 AP` and `0.5579 AP50` on the fixed
  `N=500` COCO val2017 subset
- offline IPU speed: long-run mean latency is `19.172 ms`, or `52.16 FPS`

The next evaluation step, if needed, is a full COCO val2017 run or an end-to-end
camera pipeline benchmark. Those are separate from this offline IPU suite.

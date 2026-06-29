#!/usr/bin/env python3
"""Render YOLO26n board accuracy and latency visuals."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

import numpy as np

from compare_yolo26n_board_output import (
    decode,
    letterbox,
    load_board_rows,
    match_by_class_iou,
    pair_summary,
    pair_summary_for_pairs,
    run_onnx,
    run_pytorch,
)

TOKENS = {
    "surface": "#FCFCFD",
    "panel": "#FFFFFF",
    "ink": "#1F2430",
    "muted": "#6F768A",
    "grid": "#E6E8F0",
    "axis": "#D7DBE7",
}
BLUE = {"base": "#A3BEFA", "mid": "#5477C4", "dark": "#2E4780"}
GOLD = {"base": "#FFE15B", "mid": "#B8A037", "dark": "#736422"}


def parse_latencies(path: Path) -> np.ndarray:
    values: list[int] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        match = re.search(r"invoke_us\[\d+\]=(\d+)", line)
        if match:
            values.append(int(match.group(1)))
    if not values:
        raise ValueError(f"no invoke_us[] samples found in {path}")
    return np.array(values, dtype=np.float32)


def parse_resources(path: Path) -> list[dict[str, float | str]]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("resource "):
            continue
        row: dict[str, float | str] = {}
        for part in line.split()[1:]:
            key, value = part.split("=", 1)
            if key == "stage":
                row[key] = value
            else:
                row[key] = float(value)
        rows.append(row)
    return rows


def load_metrics(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def class_name(class_id: int) -> str:
    return {0: "person", 5: "bus"}.get(class_id, f"class {class_id}")


def add_header(fig, ax, title: str, subtitle: str) -> None:
    ax.set_title("")
    fig.subplots_adjust(top=0.84)
    left = ax.get_position().x0
    fig.text(left, 0.95, title, ha="left", va="top", fontsize=16, fontweight="bold", color=TOKENS["ink"])
    fig.text(left, 0.90, subtitle, ha="left", va="top", fontsize=10, color=TOKENS["muted"])


def plot_latency(latencies_us: np.ndarray, out_path: Path) -> dict[str, float]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ms = latencies_us / 1000.0
    stats = {
        "samples": float(len(ms)),
        "min_ms": float(np.min(ms)),
        "mean_ms": float(np.mean(ms)),
        "median_ms": float(np.median(ms)),
        "p95_ms": float(np.percentile(ms, 95)),
        "max_ms": float(np.max(ms)),
        "fps": float(1000.0 / np.mean(ms)),
    }

    fig, ax = plt.subplots(figsize=(8.8, 4.8), dpi=150)
    fig.patch.set_facecolor(TOKENS["surface"])
    ax.set_facecolor(TOKENS["panel"])
    ax.hist(ms, bins=min(16, max(5, int(np.sqrt(len(ms))))), color=BLUE["base"], edgecolor=BLUE["dark"], linewidth=0.8)
    ax.axvline(stats["mean_ms"], color=GOLD["dark"], linestyle="--", linewidth=1.5, label=f"mean {stats['mean_ms']:.2f} ms")
    ax.axvline(stats["p95_ms"], color=TOKENS["muted"], linestyle=":", linewidth=1.2, label=f"p95 {stats['p95_ms']:.2f} ms")
    ax.set_xlabel("Invoke latency (ms)")
    ax.set_ylabel("Frames")
    ax.grid(axis="y", color=TOKENS["grid"], linewidth=0.8)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(TOKENS["axis"])
    ax.spines["bottom"].set_color(TOKENS["axis"])
    ax.tick_params(colors=TOKENS["muted"])
    ax.legend(frameon=False, loc="upper right")
    add_header(fig, ax, "YOLO26n board invoke latency", f"{len(ms)} measured IPU invokes; warmup excluded; FPS from mean latency")
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)
    return stats


def plot_latency_timeline(logs: list[Path], out_path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(9.6, 4.8), dpi=150)
    fig.patch.set_facecolor(TOKENS["surface"])
    ax.set_facecolor(TOKENS["panel"])
    for log in logs:
        ms = parse_latencies(log) / 1000.0
        ax.plot(np.arange(len(ms)), ms, linewidth=0.9, label=log.stem)
    ax.set_xlabel("Measured invoke index")
    ax.set_ylabel("Latency (ms)")
    ax.grid(axis="y", color=TOKENS["grid"], linewidth=0.8)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(TOKENS["axis"])
    ax.spines["bottom"].set_color(TOKENS["axis"])
    ax.tick_params(colors=TOKENS["muted"])
    ax.legend(frameon=False, loc="upper right", fontsize=8)
    add_header(fig, ax, "YOLO26n latency stability", "Measured IPU invokes across repeated board runs; warmup excluded")
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def plot_latency_boxplot(logs: list[Path], out_path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    values = [parse_latencies(log) / 1000.0 for log in logs]
    labels = [log.stem.replace("yolo26n_perf_", "") for log in logs]
    fig, ax = plt.subplots(figsize=(8.8, 4.8), dpi=150)
    fig.patch.set_facecolor(TOKENS["surface"])
    ax.set_facecolor(TOKENS["panel"])
    bp = ax.boxplot(values, tick_labels=labels, patch_artist=True, showfliers=False)
    for patch in bp["boxes"]:
        patch.set_facecolor(BLUE["base"])
        patch.set_edgecolor(BLUE["dark"])
    for part in ("whiskers", "caps", "medians"):
        for item in bp[part]:
            item.set_color(BLUE["dark"] if part != "medians" else GOLD["dark"])
    ax.set_ylabel("Latency (ms)")
    ax.grid(axis="y", color=TOKENS["grid"], linewidth=0.8)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(TOKENS["axis"])
    ax.spines["bottom"].set_color(TOKENS["axis"])
    ax.tick_params(colors=TOKENS["muted"])
    add_header(fig, ax, "YOLO26n latency by run", "Boxplots compare repeated board performance runs; outliers hidden for readability")
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def plot_ap_metrics(metrics: dict, out_path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    metric_names = ["AP", "AP50", "AP75"]
    paths = [name for name in ("board", "onnx", "pytorch") if name in metrics]
    x = np.arange(len(metric_names))
    width = 0.22
    colors = [BLUE["base"], GOLD["base"], "#A3D576"]
    fig, ax = plt.subplots(figsize=(8.8, 4.8), dpi=150)
    fig.patch.set_facecolor(TOKENS["surface"])
    ax.set_facecolor(TOKENS["panel"])
    for idx, name in enumerate(paths):
        vals = [metrics[name][metric] for metric in metric_names]
        ax.bar(x + (idx - (len(paths) - 1) / 2) * width, vals, width, label=name, color=colors[idx], edgecolor=TOKENS["ink"], linewidth=0.5)
    ax.set_xticks(x)
    ax.set_xticklabels(metric_names)
    ax.set_ylim(0, 1)
    ax.set_ylabel("COCO score")
    ax.grid(axis="y", color=TOKENS["grid"], linewidth=0.8)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(TOKENS["axis"])
    ax.spines["bottom"].set_color(TOKENS["axis"])
    ax.tick_params(colors=TOKENS["muted"])
    ax.legend(frameon=False, loc="upper right")
    add_header(fig, ax, "YOLO26n COCO subset accuracy", "COCO bbox metrics on the fixed validation subset")
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def plot_resources(resources: list[dict[str, float | str]], out_path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    labels = [str(row["stage"]) for row in resources]
    rss = [float(row["vmrss_kb"]) / 1024.0 for row in resources]
    mem = [float(row["memavailable_kb"]) / 1024.0 for row in resources]
    x = np.arange(len(labels))
    fig, ax = plt.subplots(figsize=(9.2, 4.8), dpi=150)
    fig.patch.set_facecolor(TOKENS["surface"])
    ax.set_facecolor(TOKENS["panel"])
    ax.bar(x - 0.18, rss, 0.36, label="runner RSS MB", color=BLUE["base"], edgecolor=BLUE["dark"], linewidth=0.6)
    ax2 = ax.twinx()
    ax2.plot(x + 0.18, mem, marker="o", color=GOLD["dark"], label="MemAvailable MB")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=25, ha="right")
    ax.set_ylabel("Runner RSS (MB)")
    ax2.set_ylabel("System MemAvailable (MB)")
    ax.grid(axis="y", color=TOKENS["grid"], linewidth=0.8)
    ax.spines["top"].set_visible(False)
    ax2.spines["top"].set_visible(False)
    ax.spines["left"].set_color(TOKENS["axis"])
    ax.spines["bottom"].set_color(TOKENS["axis"])
    ax2.spines["right"].set_color(TOKENS["axis"])
    ax.tick_params(colors=TOKENS["muted"])
    ax2.tick_params(colors=TOKENS["muted"])
    lines, line_labels = ax.get_legend_handles_labels()
    lines2, line_labels2 = ax2.get_legend_handles_labels()
    ax.legend(lines + lines2, line_labels + line_labels2, frameon=False, loc="upper right")
    add_header(fig, ax, "YOLO26n board resource profile", "RSS and system available memory sampled by runner stage")
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def plot_coco_examples(examples_path: Path, out_path: Path) -> None:
    import cv2
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle

    examples = json.loads(examples_path.read_text(encoding="utf-8"))[:8]
    if not examples:
        return
    cols = 2
    rows = int(np.ceil(len(examples) / cols))
    fig, axes = plt.subplots(rows, cols, figsize=(10, 4.2 * rows), dpi=130)
    fig.patch.set_facecolor(TOKENS["surface"])
    flat_axes = np.array(axes).reshape(-1)
    for ax, example in zip(flat_axes, examples):
        image = cv2.imread(example["image_path"], cv2.IMREAD_COLOR)
        if image is None:
            ax.axis("off")
            continue
        ax.imshow(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
        ax.axis("off")
        for gt in example["gt"]:
            x, y, w, h = gt["bbox"]
            ax.add_patch(Rectangle((x, y), w, h, fill=False, edgecolor=GOLD["dark"], linewidth=1.4, linestyle="--"))
        for det in example["board"][:12]:
            x, y, w, h = det["bbox"]
            ax.add_patch(Rectangle((x, y), w, h, fill=False, edgecolor=BLUE["dark"], linewidth=1.4))
        ax.set_title(f"id={example['image_id']} TP={example['tp']} FP={example['fp']} FN={example['fn']}", fontsize=9, color=TOKENS["ink"])
    for ax in flat_axes[len(examples) :]:
        ax.axis("off")
    fig.text(0.06, 0.98, "COCO subset error examples", ha="left", va="top", fontsize=16, fontweight="bold", color=TOKENS["ink"])
    fig.text(0.06, 0.955, "Solid blue: board detections; dashed gold: COCO ground truth", ha="left", va="top", fontsize=10, color=TOKENS["muted"])
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def plot_detections(image_path: Path, board: np.ndarray, pytorch: np.ndarray, pairs: list[tuple[int, int, float]], out_path: Path) -> None:
    import cv2
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle

    image = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
    if image is None:
        raise FileNotFoundError(image_path)
    rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)

    fig, ax = plt.subplots(figsize=(8.8, 7.2), dpi=150)
    fig.patch.set_facecolor(TOKENS["surface"])
    ax.imshow(rgb)
    ax.axis("off")

    pair_by_board = {board_i: (ref_i, iou) for board_i, ref_i, iou in pairs}
    for i, row in enumerate(board):
        x1, y1, x2, y2 = row[1:5]
        cls = int(row[6])
        label_y = min(float(y2) - 4, float(y1) + 15 + (i % 3) * 18)
        ax.add_patch(Rectangle((x1, y1), x2 - x1, y2 - y1, fill=False, edgecolor=BLUE["dark"], linewidth=2.0))
        ax.text(
            x1 + 4,
            label_y,
            f"board {class_name(cls)} {row[5]:.2f}",
            fontsize=8,
            color=TOKENS["panel"],
            bbox={"facecolor": BLUE["dark"], "edgecolor": BLUE["dark"], "pad": 2},
        )
        if i in pair_by_board:
            ref_i, _ = pair_by_board[i]
            rx1, ry1, rx2, ry2 = pytorch[ref_i, 1:5]
            ax.add_patch(
                Rectangle((rx1, ry1), rx2 - rx1, ry2 - ry1, fill=False, edgecolor=GOLD["dark"], linewidth=1.5, linestyle="--")
            )

    add_header(fig, ax, "YOLO26n board detections on bus.jpg", "Solid blue: board output; dashed gold: matched PyTorch reference")
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def build_rows(board_output: Path, image_path: Path, onnx_path: Path, weights_path: Path, conf: float, imgsz: int):
    import cv2

    image = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
    if image is None:
        raise FileNotFoundError(image_path)
    height, width = image.shape[:2]
    letterboxed, scale, left, top = letterbox(image, imgsz)
    board_rows = load_board_rows(board_output)
    onnx_rows = run_onnx(onnx_path, letterboxed)
    torch_boxes = run_pytorch(weights_path, image_path, imgsz)
    torch_rows = np.column_stack(
        [
            np.arange(len(torch_boxes), dtype=np.float32),
            torch_boxes[:, :4],
            torch_boxes[:, 4],
            np.rint(torch_boxes[:, 5]),
            torch_boxes[:, 5],
        ]
    )
    board = decode(board_rows, scale, left, top, width, height, conf)
    onnx = decode(onnx_rows, scale, left, top, width, height, conf)
    pytorch = torch_rows[torch_rows[:, 5] >= conf]
    return board, onnx, pytorch, match_by_class_iou(board, pytorch)


def write_summary(path: Path, latency_stats: dict[str, float], board: np.ndarray, onnx: np.ndarray, pytorch: np.ndarray, pairs, detection_png: Path, latency_png: Path) -> None:
    lines = [
        "# YOLO26n Board Experiment Visual Summary",
        "",
        "## Quantitative Results",
        "",
        "| Metric | Value |",
        "| --- | ---: |",
        f"| Board detections | {len(board)} |",
        f"| ONNX detections | {len(onnx)} |",
        f"| PyTorch detections | {len(pytorch)} |",
        f"| Accuracy vs ONNX | {pair_summary('board_vs_onnx', board, onnx)} |",
        f"| Accuracy vs PyTorch | {pair_summary_for_pairs('board_vs_pytorch_iou_matched', board, pytorch, pairs)} |",
        f"| Latency samples | {int(latency_stats['samples'])} |",
        f"| Mean invoke latency | {latency_stats['mean_ms']:.3f} ms |",
        f"| P95 invoke latency | {latency_stats['p95_ms']:.3f} ms |",
        f"| Min / max invoke latency | {latency_stats['min_ms']:.3f} / {latency_stats['max_ms']:.3f} ms |",
        f"| FPS from mean invoke latency | {latency_stats['fps']:.2f} |",
        "",
        "## Visual Results",
        "",
        f"![YOLO26n board detections]({detection_png.name})",
        "",
        f"![YOLO26n invoke latency distribution]({latency_png.name})",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def self_test() -> None:
    tmp = Path("/tmp/yolo26n_perf_parse_self_test.log")
    tmp.write_text(
        "resource stage=start vmrss_kb=1 vmhwm_kb=2 memfree_kb=3 memavailable_kb=4 variable_buffer_size=5 input_buffer_size=6 output_buffer_size=7\n"
        "invoke_us[0]=10\nnoise\ninvoke_us[1]=20\n",
        encoding="utf-8",
    )
    np.testing.assert_allclose(parse_latencies(tmp), np.array([10, 20], dtype=np.float32))
    assert parse_resources(tmp)[0]["stage"] == "start"
    print("self-test ok")


def main() -> None:
    if "--self-test" in sys.argv:
        self_test()
        return

    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--perf-log", required=True, type=Path)
    parser.add_argument("--board-output", required=True, type=Path)
    parser.add_argument("--image", required=True, type=Path)
    parser.add_argument("--onnx", required=True, type=Path)
    parser.add_argument("--weights", required=True, type=Path)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--perf-logs", nargs="*", type=Path)
    parser.add_argument("--metrics-json", type=Path)
    parser.add_argument("--error-examples", type=Path)
    parser.add_argument("--conf", type=float, default=0.25)
    parser.add_argument("--imgsz", type=int, default=640)
    args = parser.parse_args()

    os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib")
    args.out_dir.mkdir(parents=True, exist_ok=True)
    latency_png = args.out_dir / "yolo26n_latency_distribution.png"
    detection_png = args.out_dir / "yolo26n_detection_overlay.png"
    timeline_png = args.out_dir / "yolo26n_latency_timeline.png"
    boxplot_png = args.out_dir / "yolo26n_latency_boxplot.png"
    ap_png = args.out_dir / "yolo26n_coco_ap.png"
    resource_png = args.out_dir / "yolo26n_resource_profile.png"
    examples_png = args.out_dir / "yolo26n_coco_error_examples.png"
    summary_md = args.out_dir / "yolo26n_experiment_visual_summary.md"

    board, onnx, pytorch, pairs = build_rows(args.board_output, args.image, args.onnx, args.weights, args.conf, args.imgsz)
    latency_stats = plot_latency(parse_latencies(args.perf_log), latency_png)
    plot_detections(args.image, board, pytorch, pairs, detection_png)
    if args.perf_logs:
        plot_latency_timeline(args.perf_logs, timeline_png)
        plot_latency_boxplot(args.perf_logs, boxplot_png)
    resources = parse_resources(args.perf_log)
    if resources:
        plot_resources(resources, resource_png)
    if args.metrics_json:
        plot_ap_metrics(load_metrics(args.metrics_json), ap_png)
    if args.error_examples:
        plot_coco_examples(args.error_examples, examples_png)
    write_summary(summary_md, latency_stats, board, onnx, pytorch, pairs, detection_png, latency_png)
    print(summary_md)
    print(detection_png)
    print(latency_png)
    for path in (timeline_png, boxplot_png, ap_png, resource_png, examples_png):
        if path.exists():
            print(path)


if __name__ == "__main__":
    main()

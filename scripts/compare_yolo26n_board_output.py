#!/usr/bin/env python3
"""Decode board YOLO26n output and compare it with ONNX/PyTorch references."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import numpy as np


def letterbox(image: np.ndarray, size: int = 640, pad_value: int = 114) -> tuple[np.ndarray, float, int, int]:
    import cv2

    height, width = image.shape[:2]
    scale = min(size / width, size / height)
    resized_w = int(round(width * scale))
    resized_h = int(round(height * scale))
    resized = cv2.resize(image, (resized_w, resized_h), interpolation=cv2.INTER_LINEAR)
    canvas = np.full((size, size, 3), pad_value, dtype=np.uint8)
    left = (size - resized_w) // 2
    top = (size - resized_h) // 2
    canvas[top : top + resized_h, left : left + resized_w] = resized
    return canvas, scale, left, top


def unletterbox_xyxy(xyxy: np.ndarray, scale: float, left: int, top: int, width: int, height: int) -> np.ndarray:
    out = xyxy.astype(np.float32).copy()
    out[:, [0, 2]] = (out[:, [0, 2]] - left) / scale
    out[:, [1, 3]] = (out[:, [1, 3]] - top) / scale
    out[:, [0, 2]] = np.clip(out[:, [0, 2]], 0, width)
    out[:, [1, 3]] = np.clip(out[:, [1, 3]], 0, height)
    return out


def load_board_rows(path: Path) -> np.ndarray:
    rows = np.fromfile(path, dtype=np.float32)
    if rows.size != 300 * 6:
        raise ValueError(f"{path} has {rows.size} float32 values, expected 1800")
    return rows.reshape(300, 6)


def run_onnx(path: Path, letterboxed_bgr: np.ndarray) -> np.ndarray:
    import cv2
    import onnxruntime as ort

    image = cv2.cvtColor(letterboxed_bgr, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
    image = np.transpose(image, (2, 0, 1))[None]
    sess = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
    return sess.run(None, {sess.get_inputs()[0].name: image})[0].reshape(300, 6)


def run_pytorch(path: Path, image_path: Path, imgsz: int) -> np.ndarray:
    os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")
    from ultralytics import YOLO

    result = YOLO(str(path))(str(image_path), imgsz=imgsz, verbose=False, device="cpu")[0]
    return result.boxes.data.cpu().numpy().astype(np.float32)


def decode(rows: np.ndarray, scale: float, left: int, top: int, width: int, height: int, conf: float) -> np.ndarray:
    keep = rows[:, 4] >= conf
    kept = rows[keep].astype(np.float32).copy()
    if kept.size == 0:
        return np.zeros((0, 8), dtype=np.float32)
    boxes = unletterbox_xyxy(kept[:, :4], scale, left, top, width, height)
    classes = np.rint(kept[:, 5:6])
    row_ids = np.flatnonzero(keep).astype(np.float32)[:, None]
    return np.concatenate([row_ids, boxes, kept[:, 4:5], classes, kept[:, 5:6]], axis=1)


def pair_summary(name: str, board: np.ndarray, ref: np.ndarray) -> str:
    pairs = [(i, i, 0.0) for i in range(min(len(board), len(ref)))]
    return pair_summary_for_pairs(name, board, ref, pairs)


def iou_xyxy(a: np.ndarray, b: np.ndarray) -> float:
    x1 = max(float(a[0]), float(b[0]))
    y1 = max(float(a[1]), float(b[1]))
    x2 = min(float(a[2]), float(b[2]))
    y2 = min(float(a[3]), float(b[3]))
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    area_a = max(0.0, float(a[2] - a[0])) * max(0.0, float(a[3] - a[1]))
    area_b = max(0.0, float(b[2] - b[0])) * max(0.0, float(b[3] - b[1]))
    union = area_a + area_b - inter
    return inter / union if union else 0.0


def match_by_class_iou(board: np.ndarray, ref: np.ndarray) -> list[tuple[int, int, float]]:
    used: set[int] = set()
    pairs: list[tuple[int, int, float]] = []
    for board_i, board_row in enumerate(board):
        best_ref = -1
        best_iou = -1.0
        for ref_i, ref_row in enumerate(ref):
            if ref_i in used or int(board_row[6]) != int(ref_row[6]):
                continue
            score = iou_xyxy(board_row[1:5], ref_row[1:5])
            if score > best_iou:
                best_iou = score
                best_ref = ref_i
        if best_ref >= 0:
            used.add(best_ref)
            pairs.append((board_i, best_ref, best_iou))
    return pairs


def pair_summary_for_pairs(name: str, board: np.ndarray, ref: np.ndarray, pairs: list[tuple[int, int, float]]) -> str:
    if not pairs:
        return f"{name}: no paired detections"
    board_rows = np.array([board[i] for i, _, _ in pairs])
    ref_rows = np.array([ref[j] for _, j, _ in pairs])
    box_diff = np.abs(board_rows[:, 1:5] - ref_rows[:, 1:5])
    score_diff = np.abs(board_rows[:, 5] - ref_rows[:, 5])
    class_mismatch = int(np.count_nonzero(board_rows[:, 6] != ref_rows[:, 6]))
    return (
        f"{name}: pairs={len(pairs)} max_box_px={box_diff.max():.3f} "
        f"mean_box_px={box_diff.mean():.3f} max_score={score_diff.max():.6f} "
        f"class_mismatch={class_mismatch}"
    )


def format_table(title: str, rows: np.ndarray, limit: int) -> list[str]:
    lines = [f"## {title}", "", "| row | x1 | y1 | x2 | y2 | score | class | raw_class |", "| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for row in rows[:limit]:
        lines.append(
            f"| {int(row[0])} | {row[1]:.3f} | {row[2]:.3f} | {row[3]:.3f} | {row[4]:.3f} | "
            f"{row[5]:.6f} | {int(row[6])} | {row[7]:.6f} |"
        )
    return lines


def format_compare(
    board: np.ndarray, onnx: np.ndarray, pytorch: np.ndarray, pytorch_pairs: list[tuple[int, int, float]], limit: int
) -> list[str]:
    pair_by_board = {board_i: (ref_i, iou) for board_i, ref_i, iou in pytorch_pairs}
    n = min(len(board), len(onnx), limit)
    lines = [
        "## Paired Deltas",
        "",
        "| idx | cls | board_score | onnx_dxy_max | onnx_dscore | torch_row | torch_iou | torch_dxy_max | torch_dscore |",
        "| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for i in range(n):
        onnx_box = float(np.abs(board[i, 1:5] - onnx[i, 1:5]).max())
        torch_i, torch_iou = pair_by_board.get(i, (-1, 0.0))
        torch_box = float(np.abs(board[i, 1:5] - pytorch[torch_i, 1:5]).max()) if torch_i >= 0 else float("nan")
        torch_score = abs(board[i, 5] - pytorch[torch_i, 5]) if torch_i >= 0 else float("nan")
        lines.append(
            f"| {i} | {int(board[i, 6])} | {board[i, 5]:.6f} | {onnx_box:.3f} | "
            f"{abs(board[i, 5] - onnx[i, 5]):.6f} | {torch_i} | {torch_iou:.6f} | {torch_box:.3f} | {torch_score:.6f} |"
        )
    return lines


def self_test() -> None:
    rows = np.zeros((300, 6), dtype=np.float32)
    rows[7] = [20, 70, 180, 150, 0.5, 4.8]
    decoded = decode(rows, scale=2.0, left=0, top=50, width=100, height=50, conf=0.25)
    expected = np.array([[7, 10, 10, 90, 50, 0.5, 5, 4.8]], dtype=np.float32)
    np.testing.assert_allclose(decoded, expected)
    print("self-test ok")


def main() -> None:
    if "--self-test" in sys.argv:
        self_test()
        return

    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--board-output", required=True, type=Path)
    parser.add_argument("--image", required=True, type=Path)
    parser.add_argument("--onnx", required=True, type=Path)
    parser.add_argument("--weights", required=True, type=Path)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--conf", type=float, default=0.25)
    parser.add_argument("--limit", type=int, default=10)
    args = parser.parse_args()

    import cv2

    image = cv2.imread(str(args.image), cv2.IMREAD_COLOR)
    if image is None:
        raise FileNotFoundError(args.image)
    height, width = image.shape[:2]
    letterboxed, scale, left, top = letterbox(image, args.imgsz)

    board_rows = load_board_rows(args.board_output)
    onnx_rows = run_onnx(args.onnx, letterboxed)
    torch_boxes = run_pytorch(args.weights, args.image, args.imgsz)
    torch_rows = np.column_stack(
        [
            np.arange(len(torch_boxes), dtype=np.float32),
            torch_boxes[:, :4],
            torch_boxes[:, 4],
            np.rint(torch_boxes[:, 5]),
            torch_boxes[:, 5],
        ]
    )

    board = decode(board_rows, scale, left, top, width, height, args.conf)
    onnx = decode(onnx_rows, scale, left, top, width, height, args.conf)
    pytorch = torch_rows[torch_rows[:, 5] >= args.conf]
    pytorch_pairs = match_by_class_iou(board, pytorch)

    lines = [
        f"# YOLO26n Board Output Alignment",
        "",
        f"image={args.image}",
        f"board_output={args.board_output}",
        f"onnx={args.onnx}",
        f"weights={args.weights}",
        f"image_shape={width}x{height} imgsz={args.imgsz}",
        f"letterbox_scale={scale:.9f} pad_left={left} pad_top={top}",
        f"conf_threshold={args.conf}",
        f"detections board={len(board)} onnx={len(onnx)} pytorch={len(pytorch)}",
        pair_summary("board_vs_onnx", board, onnx),
        pair_summary_for_pairs("board_vs_pytorch_iou_matched", board, pytorch, pytorch_pairs),
        "",
    ]
    lines += format_table("Board Decoded Original-Image Coordinates", board, args.limit)
    lines += [""] + format_table("ONNX Decoded Original-Image Coordinates", onnx, args.limit)
    lines += [""] + format_table("PyTorch Original-Image Coordinates", pytorch, args.limit)
    lines += [""] + format_compare(board, onnx, pytorch, pytorch_pairs, args.limit)
    print("\n".join(lines))


if __name__ == "__main__":
    main()

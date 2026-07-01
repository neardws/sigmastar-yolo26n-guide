#!/usr/bin/env python3
"""Prepare one YOLO26n 640x640 NV12 input file for the board runner."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

from compare_yolo26n_board_output import letterbox


def bgr_to_nv12(image: np.ndarray, size: int) -> bytes:
    try:
        import cv2
    except ModuleNotFoundError as exc:
        raise SystemExit("opencv-python-headless is required: pip install opencv-python-headless") from exc

    letterboxed, _, _, _ = letterbox(image, size)
    i420 = cv2.cvtColor(letterboxed, cv2.COLOR_BGR2YUV_I420).reshape(-1)
    y_size = size * size
    uv_size = y_size // 4
    y = i420[:y_size]
    u = i420[y_size : y_size + uv_size]
    v = i420[y_size + uv_size : y_size + uv_size * 2]
    uv = np.empty(uv_size * 2, dtype=np.uint8)
    uv[0::2] = u
    uv[1::2] = v
    return np.concatenate([y, uv]).tobytes()


def self_test() -> None:
    image = np.zeros((3, 5, 3), dtype=np.uint8)
    nv12 = bgr_to_nv12(image, 4)
    assert len(nv12) == 4 * 4 * 3 // 2
    print("self-test ok")


def main() -> None:
    if "--self-test" in sys.argv:
        self_test()
        return

    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--image", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--imgsz", type=int, default=640)
    args = parser.parse_args()

    import cv2

    image = cv2.imread(str(args.image), cv2.IMREAD_COLOR)
    if image is None:
        raise FileNotFoundError(args.image)

    height, width = image.shape[:2]
    _, scale, left, top = letterbox(image, args.imgsz)
    nv12 = bgr_to_nv12(image, args.imgsz)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(nv12)

    print(f"image={args.image}")
    print(f"output={args.output}")
    print(f"image_shape={width}x{height}")
    print(f"letterbox_scale={scale:.9f}")
    print(f"pad_left={left}")
    print(f"pad_top={top}")
    print(f"wrote_bytes={len(nv12)}")


if __name__ == "__main__":
    main()

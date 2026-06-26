#!/usr/bin/env python3
"""YOLO26n image preprocessing for SGS calibration and simulation."""

from __future__ import annotations

import cv2
import numpy as np


def letterbox(image: np.ndarray, size: int = 640, pad_value: int = 114) -> np.ndarray:
    height, width = image.shape[:2]
    scale = min(size / height, size / width)
    resized_w = int(round(width * scale))
    resized_h = int(round(height * scale))
    resized = cv2.resize(image, (resized_w, resized_h), interpolation=cv2.INTER_LINEAR)

    canvas = np.full((size, size, 3), pad_value, dtype=np.uint8)
    top = (size - resized_h) // 2
    left = (size - resized_w) // 2
    canvas[top : top + resized_h, left : left + resized_w] = resized
    return canvas


def image_preprocess(img_path: str, norm: bool = True) -> np.ndarray:
    image = cv2.imread(img_path, cv2.IMREAD_COLOR)
    if image is None:
        raise FileNotFoundError(f"No such image: {img_path}")

    image = letterbox(image)
    image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    if norm:
        image = image.astype("float32") / 255.0
    else:
        image = image.astype("uint8")
    image = np.transpose(image, (2, 0, 1))
    return np.expand_dims(image, 0)

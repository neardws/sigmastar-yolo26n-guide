#!/usr/bin/env python3
"""Export official YOLO26n weights to ONNX variants used by the SGS flow."""

from __future__ import annotations

import argparse
import hashlib
import shutil
from pathlib import Path

import numpy as np
import onnx
from onnx import checker, numpy_helper, shape_inference
from ultralytics import YOLO


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def move_exported(exported: str | Path, dst: Path) -> Path:
    src = Path(exported)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.resolve() != dst.resolve():
        if dst.exists():
            dst.unlink()
        src.replace(dst)
    return dst


def output_shapes(path: Path) -> list[list[int | str]]:
    model = onnx.load(path)
    shapes: list[list[int | str]] = []
    for output in model.graph.output:
        dims: list[int | str] = []
        for dim in output.type.tensor_type.shape.dim:
            dims.append(dim.dim_value if dim.dim_value else dim.dim_param)
        shapes.append(dims)
    return shapes


def patch_resize_to_sizes(src: Path, dst: Path, *, sgs_empty_scales: bool) -> int:
    model = onnx.load(src)
    inferred = shape_inference.infer_shapes(model)
    shapes: dict[str, list[int | None]] = {}
    for collection in (inferred.graph.input, inferred.graph.value_info, inferred.graph.output):
        for value_info in collection:
            shapes[value_info.name] = [
                dim.dim_value if dim.dim_value else None
                for dim in value_info.type.tensor_type.shape.dim
            ]

    patched = 0
    for node in model.graph.node:
        if node.op_type != "Resize":
            continue
        out_shape = shapes.get(node.output[0])
        if not out_shape or any(dim is None for dim in out_shape):
            raise RuntimeError(f"Resize output shape is not static: {node.name} -> {out_shape}")

        sizes_name = node.name.strip("/").replace("/", "_") + "_sizes"
        model.graph.initializer.append(
            numpy_helper.from_array(np.asarray(out_shape, dtype=np.int64), sizes_name)
        )

        roi = node.input[1] if len(node.input) > 1 else ""
        if sgs_empty_scales:
            node.input[:] = [node.input[0], roi, "", sizes_name]
        elif len(node.input) == 3:
            node.input.append(sizes_name)
        else:
            node.input[3] = sizes_name
        patched += 1

    if not sgs_empty_scales:
        checker.check_model(model)
    onnx.save(model, dst)
    return patched


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--weights", default="yolo26n.pt")
    parser.add_argument("--out-dir", default="artifacts/yolo26n")
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--opset", type=int, default=12)
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    e2e_model = YOLO(args.weights)
    e2e_onnx = move_exported(
        e2e_model.export(
            format="onnx",
            imgsz=args.imgsz,
            dynamic=False,
            simplify=True,
            opset=args.opset,
            nms=False,
        ),
        out_dir / "yolo26n.onnx",
    )

    raw_model = YOLO(args.weights)
    raw_model.model.model[-1].end2end = False
    raw_onnx = move_exported(
        raw_model.export(
            format="onnx",
            imgsz=args.imgsz,
            dynamic=False,
            simplify=True,
            opset=args.opset,
            nms=False,
        ),
        out_dir / "yolo26n_raw.onnx",
    )

    resize_checked = out_dir / "yolo26n_raw_resize_sizes.onnx"
    resize_sgs = out_dir / "yolo26n_raw_resize_sizes_sgs.onnx"
    checked_count = patch_resize_to_sizes(raw_onnx, resize_checked, sgs_empty_scales=False)
    sgs_count = patch_resize_to_sizes(raw_onnx, resize_sgs, sgs_empty_scales=True)

    weights_path = Path(args.weights)
    if weights_path.exists():
        copied = out_dir / weights_path.name
        if weights_path.resolve() != copied.resolve():
            shutil.copy2(weights_path, copied)

    for path in sorted(out_dir.glob("yolo26n*")):
        print(f"{path} sha256={sha256(path)} shapes={output_shapes(path) if path.suffix == '.onnx' else '-'}")
    print(f"patched_resize_nodes checked={checked_count} sgs={sgs_count}")


if __name__ == "__main__":
    main()

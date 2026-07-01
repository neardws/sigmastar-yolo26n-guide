#!/usr/bin/env python3
"""Export official YOLO26n weights to ONNX variants used by the SGS flow."""

from __future__ import annotations

import argparse
import hashlib
import re
import shutil
from pathlib import Path

import numpy as np
import onnx
import ultralytics
from onnx import checker, helper, numpy_helper, shape_inference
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


def patch_head_matmuls(src: Path, dst: Path) -> int:
    model = onnx.load(src)
    inferred = shape_inference.infer_shapes(model)
    shapes: dict[str, list[int | None]] = {}
    for collection in (inferred.graph.input, inferred.graph.value_info, inferred.graph.output):
        for value_info in collection:
            shapes[value_info.name] = [
                dim.dim_value if dim.dim_value else None
                for dim in value_info.type.tensor_type.shape.dim
            ]

    def clean(name: str) -> str:
        return re.sub(r"[^A-Za-z0-9_]", "_", name.strip("/")) or "matmul"

    def shape_tensor(name: str, dims: list[int]) -> onnx.TensorProto:
        return numpy_helper.from_array(np.asarray(dims, dtype=np.int64), name)

    patched = 0
    new_nodes: list[onnx.NodeProto] = []
    new_initializers: list[onnx.TensorProto] = []
    for node in model.graph.node:
        if node.op_type != "MatMul":
            new_nodes.append(node)
            continue

        a_shape = shapes.get(node.input[0])
        b_shape = shapes.get(node.input[1])
        out_shape = shapes.get(node.output[0])
        if not (a_shape and b_shape and out_shape and len(a_shape) == len(b_shape) == len(out_shape) == 4):
            new_nodes.append(node)
            continue
        if a_shape[0] != 1 or b_shape[0] != 1 or a_shape[1] != b_shape[1] or a_shape[1] <= 1:
            new_nodes.append(node)
            continue

        heads = a_shape[1]
        rows, depth = a_shape[2], a_shape[3]
        rhs_depth, cols = b_shape[2], b_shape[3]
        assert depth == rhs_depth
        assert out_shape == [1, heads, rows, cols]

        base = clean(node.name)
        a_splits = [f"{base}_a_h{idx}" for idx in range(heads)]
        b_splits = [f"{base}_b_h{idx}" for idx in range(heads)]
        new_nodes.append(helper.make_node("Split", [node.input[0]], a_splits, name=f"{base}_split_a", axis=1, split=[1] * heads))
        new_nodes.append(helper.make_node("Split", [node.input[1]], b_splits, name=f"{base}_split_b", axis=1, split=[1] * heads))

        head_outputs: list[str] = []
        for idx in range(heads):
            a3 = f"{base}_a3_h{idx}"
            b3 = f"{base}_b3_h{idx}"
            matmul_out = f"{base}_mm_h{idx}"
            out4 = f"{base}_out4_h{idx}"
            a_shape_name = f"{base}_a3_shape_h{idx}"
            b_shape_name = f"{base}_b3_shape_h{idx}"
            out_shape_name = f"{base}_out4_shape_h{idx}"
            new_initializers.extend([
                shape_tensor(a_shape_name, [1, rows, depth]),
                shape_tensor(b_shape_name, [1, depth, cols]),
                shape_tensor(out_shape_name, [1, 1, rows, cols]),
            ])
            new_nodes.append(helper.make_node("Reshape", [a_splits[idx], a_shape_name], [a3], name=f"{base}_reshape_a_h{idx}"))
            new_nodes.append(helper.make_node("Reshape", [b_splits[idx], b_shape_name], [b3], name=f"{base}_reshape_b_h{idx}"))
            new_nodes.append(helper.make_node("MatMul", [a3, b3], [matmul_out], name=f"{base}_matmul_h{idx}"))
            new_nodes.append(helper.make_node("Reshape", [matmul_out, out_shape_name], [out4], name=f"{base}_reshape_out_h{idx}"))
            head_outputs.append(out4)

        new_nodes.append(helper.make_node("Concat", head_outputs, [node.output[0]], name=f"{base}_concat_heads", axis=1))
        patched += 1

    model.graph.ClearField("node")
    model.graph.node.extend(new_nodes)
    model.graph.initializer.extend(new_initializers)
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
    resize_sgs_headsplit = out_dir / "yolo26n_raw_resize_sizes_sgs_headsplit.onnx"
    checked_count = patch_resize_to_sizes(raw_onnx, resize_checked, sgs_empty_scales=False)
    sgs_count = patch_resize_to_sizes(raw_onnx, resize_sgs, sgs_empty_scales=True)
    headsplit_count = patch_head_matmuls(resize_sgs, resize_sgs_headsplit)

    weights_path = Path(args.weights)
    if weights_path.exists():
        copied = out_dir / weights_path.name
        if weights_path.resolve() != copied.resolve():
            shutil.copy2(weights_path, copied)

    asset_image = Path(ultralytics.__file__).resolve().parent / "assets" / "bus.jpg"
    if asset_image.exists():
        shutil.copy2(asset_image, out_dir / "bus.jpg")

    for path in sorted(out_dir.glob("yolo26n*")):
        print(f"{path} sha256={sha256(path)} shapes={output_shapes(path) if path.suffix == '.onnx' else '-'}")
    print(f"patched_resize_nodes checked={checked_count} sgs={sgs_count} headsplit_matmul_nodes={headsplit_count}")


if __name__ == "__main__":
    main()

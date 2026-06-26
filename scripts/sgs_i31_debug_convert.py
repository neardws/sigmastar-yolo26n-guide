#!/usr/bin/env python3
"""Run the experimental Debug.sim conversion inside SGS_IPU_Toolchain."""

from __future__ import annotations

import argparse
import importlib
import os
import pkgutil
import sys


def map_sgs_schema() -> tuple[int, int]:
    import calibrator_custom.third_party.tflite1_14 as tflite_base
    import calibrator_custom.third_party.tflite_sgs as tflite_sgs

    patched_modules = 0
    patched_attrs = 0
    for modinfo in pkgutil.iter_modules(tflite_sgs.__path__):
        name = modinfo.name
        try:
            sgs_mod = importlib.import_module(f"calibrator_custom.third_party.tflite_sgs.{name}")
            base_mod = importlib.import_module(f"calibrator_custom.third_party.tflite1_14.{name}")
        except Exception:
            continue
        changed = False
        for attr, value in vars(sgs_mod).items():
            if attr.startswith("__"):
                continue
            setattr(base_mod, attr, value)
            patched_attrs += 1
            changed = True
        if changed:
            patched_modules += 1

    subgraph = importlib.import_module("calibrator_custom.third_party.tflite1_14.SubGraph")

    def add_sub_sync_info(builder, sub_sync_info):
        if sub_sync_info is not None:
            import flatbuffers

            builder.PrependUOffsetTRelativeSlot(
                19, flatbuffers.number_types.UOffsetTFlags.py_type(sub_sync_info), 0
            )

    subgraph.SubGraphAddSubSyncInfo = add_sub_sync_info
    subgraph.AddSubSyncInfo = add_sub_sync_info
    _ = tflite_base
    return patched_modules, patched_attrs


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-file", required=True)
    parser.add_argument("--input-config", required=True)
    parser.add_argument("--output-file", required=True)
    parser.add_argument("--input-shapes", default="1,3,640,640")
    parser.add_argument("--input-arrays", default="images")
    parser.add_argument("--output-arrays", default="output0")
    parser.add_argument("--soc-version", default="SSC8627")
    parser.add_argument("--internal-version", default="I31.0.0")
    args = parser.parse_args()

    sys.path.insert(0, "Scripts")
    sys.path.insert(0, "Scripts/ConvertTool")
    os.environ.setdefault("IPU_TOOL", os.environ.get("SGS_IPU_DIR", os.getcwd()))

    import calibrator_custom

    calibrator_custom.versions.VERSION = args.internal_version
    patched_modules, patched_attrs = map_sgs_schema()
    print(f"target_soc {args.soc_version}")
    print(f"schema_map modules={patched_modules} attrs={patched_attrs}")
    print(
        "forced_version",
        calibrator_custom.utils.get_entire_sdk_version(),
        calibrator_custom.utils.get_sdk_version(),
    )

    import ConvertTool

    sys.argv = [
        "ConvertTool.py",
        "onnx",
        "--model_file",
        args.model_file,
        "--input_config",
        args.input_config,
        "--output_file",
        args.output_file,
        "--input_shapes",
        args.input_shapes,
        "--input_arrays",
        args.input_arrays,
        "--output_arrays",
        args.output_arrays,
        "--skip_simplify",
        "--show_log",
        "--to_debug",
    ]
    ConvertTool.main()


if __name__ == "__main__":
    main()

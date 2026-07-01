#!/usr/bin/env bash
set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
workspace="$(cd "$script_dir/.." && pwd)"

TOOLCHAIN_DIR="${TOOLCHAIN_DIR:-$workspace/SGS_IPU_Toolchain_26042818}"
MODEL_FILE="${MODEL_FILE:-$workspace/artifacts/yolo26n/yolo26n.onnx}"
INPUT_CONFIG="${INPUT_CONFIG:-$workspace/configs/yolo26n/input_config_nv12.ini}"
PREPROCESS="${PREPROCESS:-$workspace/scripts/yolo26n_preprocess.py}"
WORK_DIR="${WORK_DIR:-$workspace/work/yolo26n_sgs26042818_one2one}"
LOG_DIR="${LOG_DIR:-$workspace/logs/yolo26n_sgs26042818_one2one}"
SOC_VERSION="${SOC_VERSION:-ifliegen}"
QUANT_LEVEL="${QUANT_LEVEL:-L5}"
PYTHON_BIN="${PYTHON_BIN:-python3}"

need_file() {
  if [[ ! -f "$1" ]]; then
    echo "missing file: $1" >&2
    exit 2
  fi
}

need_dir() {
  if [[ ! -d "$1" ]]; then
    echo "missing directory: $1" >&2
    exit 2
  fi
}

need_dir "$TOOLCHAIN_DIR"
need_file "$TOOLCHAIN_DIR/cfg_env.sh"
need_file "$TOOLCHAIN_DIR/Scripts/ConvertTool/ConvertTool.py"
need_file "$TOOLCHAIN_DIR/Scripts/calibrator/calibrator.py"
need_file "$TOOLCHAIN_DIR/Scripts/calibrator/compiler.py"
need_file "$MODEL_FILE"
need_file "$INPUT_CONFIG"
need_file "$PREPROCESS"

if [[ -z "${CALIB_IMAGES:-}" ]]; then
  for candidate in \
    "$workspace/artifacts/yolo26n/bus.jpg" \
    "$workspace/.venv-yolo26/lib/python3.12/site-packages/ultralytics/assets/bus.jpg" \
    "$workspace/.venv-yolo26/lib/python3.11/site-packages/ultralytics/assets/bus.jpg" \
    "$workspace/.venv-yolo26/lib/python3.10/site-packages/ultralytics/assets/bus.jpg"
  do
    if [[ -f "$candidate" ]]; then
      CALIB_IMAGES="$candidate"
      break
    fi
  done
fi

if [[ -z "${CALIB_IMAGES:-}" ]]; then
  echo "CALIB_IMAGES is required when bus.jpg is not available." >&2
  exit 2
fi

need_file "$CALIB_IMAGES"
mkdir -p "$WORK_DIR" "$LOG_DIR"

float_sim="$WORK_DIR/yolo26n_float.sim"
fixed_sim="$WORK_DIR/yolo26n_fixed.sim"
offline_img="$WORK_DIR/yolo26n_640x640.img"
local_model="$WORK_DIR/$(basename "$MODEL_FILE")"
cp -f "$MODEL_FILE" "$local_model"

run_step() {
  local name="$1"
  shift
  echo "== $name =="
  "$@" 2>&1 | tee "$LOG_DIR/$name.log"
}

(
  cd "$TOOLCHAIN_DIR"
  # shellcheck disable=SC1091
  source "$TOOLCHAIN_DIR/cfg_env.sh" >/dev/null 2>&1

  run_step show_sdk_info \
    "$PYTHON_BIN" "$TOOLCHAIN_DIR/DumpDebug/show_sdk_info.py"

  run_step onnx_to_float \
    "$PYTHON_BIN" "$TOOLCHAIN_DIR/Scripts/ConvertTool/ConvertTool.py" onnx \
      --model_file "$local_model" \
      --input_config "$INPUT_CONFIG" \
      --output_file "$float_sim" \
      --input_shapes 1,3,640,640 \
      --input_arrays images \
      --output_arrays output0 \
      --skip_simplify \
      --soc_version "$SOC_VERSION"

  run_step float_to_fixed \
    "$PYTHON_BIN" "$TOOLCHAIN_DIR/Scripts/calibrator/calibrator.py" \
      -i "$CALIB_IMAGES" \
      -m "$float_sim" \
      --input_config "$INPUT_CONFIG" \
      -n "$PREPROCESS" \
      --quant_level "$QUANT_LEVEL" \
      -o "$fixed_sim" \
      --soc_version "$SOC_VERSION" \
      --num_process 1

  run_step fixed_to_img \
    "$PYTHON_BIN" "$TOOLCHAIN_DIR/Scripts/calibrator/compiler.py" \
      -m "$fixed_sim" \
      --input_config "$INPUT_CONFIG" \
      -o "$offline_img" \
      --soc_version "$SOC_VERSION"
)

sha256sum "$MODEL_FILE" "$float_sim" "$fixed_sim" "$offline_img" | tee "$LOG_DIR/checksums.txt"

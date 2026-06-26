#!/usr/bin/env bash
set -euo pipefail

SOC_VERSION="${SOC_VERSION:-SSC8627}"
DOCKER_IMAGE="${DOCKER_IMAGE:-sigmastar-sgs-py37:local}"
QUANT_LEVEL="${QUANT_LEVEL:-L5}"

if [[ "${1:-}" != "--inside-docker" ]]; then
  script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  workspace="${WORKSPACE:-$(cd "$script_dir/.." && pwd)}"
  mkdir -p "$workspace/work/yolo26n_sgs" "$workspace/logs"
  docker run --rm \
    --user "$(id -u):$(id -g)" \
    -e HOME=/tmp \
    -e SOC_VERSION="$SOC_VERSION" \
    -e QUANT_LEVEL="$QUANT_LEVEL" \
    -e CALIB_IMAGES="${CALIB_IMAGES:-}" \
    -v "$workspace:/work" \
    "$DOCKER_IMAGE" \
    bash /work/scripts/yolo26n_sgs_convert.sh --inside-docker
  exit
fi

workspace="/work"
toolchain_dir="${TOOLCHAIN_DIR:-$workspace/SGS_IPU_Toolchain_v1.3.8}"
work_dir="${WORK_DIR:-$workspace/work/yolo26n_sgs}"
log_dir="${LOG_DIR:-$workspace/logs/yolo26n_sgs}"
model_file="${MODEL_FILE:-$workspace/artifacts/yolo26n/yolo26n_raw_resize_sizes_sgs.onnx}"
input_config="${INPUT_CONFIG:-$workspace/configs/yolo26n/input_config_nv12.ini}"
preprocess="${PREPROCESS:-$workspace/scripts/yolo26n_preprocess.py}"
float_sim="${FLOAT_SIM:-$work_dir/yolo26n_float.sim}"
fixed_sim="${FIXED_SIM:-$work_dir/yolo26n_fixed.sim}"
offline_img="${OFFLINE_IMG:-$work_dir/yolo26n_640x640.img}"

if [[ -z "${CALIB_IMAGES:-}" ]]; then
  for candidate in \
    "$workspace/artifacts/yolo26n/bus.jpg" \
    "$workspace/.venv-yolo26/lib/python3.12/site-packages/ultralytics/assets/bus.jpg"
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

mkdir -p "$work_dir" "$log_dir"
local_model="$work_dir/$(basename "$model_file")"
cp -f "$model_file" "$local_model"
export LD_LIBRARY_PATH="${LD_LIBRARY_PATH:-}"
export PYTHONPATH="${PYTHONPATH:-}"
cd "$toolchain_dir"
source "$toolchain_dir/cfg_env.sh" >/dev/null 2>&1
cd "$work_dir"

run_step() {
  local name="$1"
  shift
  echo "== $name =="
  "$@" 2>&1 | tee "$log_dir/$name.log"
}

run_step show_sdk_info \
  python3 "$toolchain_dir/DumpDebug/show_sdk_info.py"

run_step onnx_to_float \
  python3 "$toolchain_dir/Scripts/ConvertTool/ConvertTool.py" onnx \
    --model_file "$local_model" \
    --input_config "$input_config" \
    --output_file "$float_sim" \
    --input_shapes 1,3,640,640 \
    --input_arrays images \
    --output_arrays output0 \
    --skip_simplify \
    --soc_version "$SOC_VERSION"

run_step float_to_fixed \
  python3 "$toolchain_dir/Scripts/calibrator/calibrator.py" \
    -i "$CALIB_IMAGES" \
    -m "$float_sim" \
    --input_config "$input_config" \
    -n "$preprocess" \
    --quant_level "$QUANT_LEVEL" \
    -o "$fixed_sim" \
    --soc_version "$SOC_VERSION" \
    --num_process 1

run_step fixed_to_img \
  python3 "$toolchain_dir/Scripts/calibrator/compiler.py" \
    -m "$fixed_sim" \
    --input_config "$input_config" \
    -o "$offline_img" \
    --soc_version "$SOC_VERSION"

sha256sum "$model_file" "$float_sim" "$fixed_sim" "$offline_img" | tee "$log_dir/checksums.txt"

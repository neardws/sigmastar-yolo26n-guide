#!/usr/bin/env bash
set -euo pipefail

SOC_VERSION="${SOC_VERSION:-SSC8627}"
DOCKER_IMAGE="${DOCKER_IMAGE:-sigmastar-sgs-py37:local}"
QUANT_LEVEL="${QUANT_LEVEL:-L5}"

if [[ "${1:-}" != "--inside-docker" ]]; then
  script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  workspace="${WORKSPACE:-$(cd "$script_dir/.." && pwd)}"
  container_work_dir="${WORK_DIR:-/work/work/yolo26n_sgs}"
  container_log_dir="${LOG_DIR:-/work/logs/yolo26n_sgs}"
  if [[ "$container_work_dir" != /work/* || "$container_log_dir" != /work/* ]]; then
    echo "WORK_DIR and LOG_DIR must be /work/... paths in host mode." >&2
    exit 2
  fi
  host_work_dir="$workspace/${container_work_dir#/work/}"
  host_log_dir="$workspace/${container_log_dir#/work/}"
  mkdir -p "$host_work_dir" "$host_log_dir"
  docker run --rm \
    --user "$(id -u):$(id -g)" \
    -e HOME=/tmp \
    -e SOC_VERSION="$SOC_VERSION" \
    -e QUANT_LEVEL="$QUANT_LEVEL" \
    -e CALIB_IMAGES="${CALIB_IMAGES:-}" \
    -e MODEL_FILE="${MODEL_FILE:-}" \
    -e WORK_DIR="$container_work_dir" \
    -e LOG_DIR="$container_log_dir" \
    -e SKIP_FIXED_TO_IMG=1 \
    -v "$workspace:/work" \
    "$DOCKER_IMAGE" \
    bash /work/scripts/yolo26n_sgs_convert.sh --inside-docker

  toolchain_dir="$workspace/SGS_IPU_Toolchain_v1.3.8"
  fixed_sim="$host_work_dir/yolo26n_fixed.sim"
  offline_sim="$fixed_sim.offline.sim"
  cmdentry="$offline_sim.cmdentry"
  offline_img="$host_work_dir/yolo26n_640x640.img"
  label_file="$host_work_dir/fake_label_yolo26n_fixed.txt"
  log_file="$host_log_dir/fixed_to_img.log"
  printf " \n \n \n \n \n \n" > "$label_file"
  echo "== fixed_to_img =="
  if ! (
    cd "$host_work_dir"
    export LD_LIBRARY_PATH="$toolchain_dir/libs/x86_32:${LD_LIBRARY_PATH:-}"
    "$toolchain_dir/bin/sgs_compiler" \
      -m "$fixed_sim" \
      -i "$toolchain_dir/Scripts/calibrator/fix2Sgs.bmp" \
      -l "$label_file" \
      -p convert_offline \
      -c Unknown
    "$toolchain_dir/bin/pack_tool" \
      -m "$offline_sim" \
      -c "$cmdentry" \
      -o "$offline_img"
  ) > "$log_file" 2>&1; then
    tail -80 "$log_file"
    exit 1
  fi
  tail -20 "$log_file"

  host_model_file="${MODEL_FILE:-$workspace/artifacts/yolo26n/yolo26n_raw_resize_sizes_sgs_headsplit.onnx}"
  if [[ "$host_model_file" == /work/* ]]; then
    host_model_file="$workspace/${host_model_file#/work/}"
  fi
  sha256sum "$host_model_file" "$host_work_dir/yolo26n_float.sim" "$fixed_sim" "$offline_img" | tee "$host_log_dir/checksums.txt"
  exit
fi

workspace="/work"
toolchain_dir="${TOOLCHAIN_DIR:-$workspace/SGS_IPU_Toolchain_v1.3.8}"
work_dir="${WORK_DIR:-$workspace/work/yolo26n_sgs}"
log_dir="${LOG_DIR:-$workspace/logs/yolo26n_sgs}"
model_file="${MODEL_FILE:-$workspace/artifacts/yolo26n/yolo26n_raw_resize_sizes_sgs_headsplit.onnx}"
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

if [[ "${SKIP_FIXED_TO_IMG:-0}" == "1" ]]; then
  sha256sum "$model_file" "$float_sim" "$fixed_sim" | tee "$log_dir/checksums_before_img.txt"
  exit
fi

run_step fixed_to_img \
  python3 "$toolchain_dir/Scripts/calibrator/compiler.py" \
    -m "$fixed_sim" \
    --input_config "$input_config" \
    -o "$offline_img" \
    --soc_version "$SOC_VERSION"

sha256sum "$model_file" "$float_sim" "$fixed_sim" "$offline_img" | tee "$log_dir/checksums.txt"

# 2026-06-26 YOLO26n Server Bring-up

## Scope

Target for this pass: official `YOLO26n`, offline single-image inference only.

Board SoC provided by the user: `SSC8627`.

Out of scope for this pass: camera input, RTSP, display, overlay UI, firmware flashing, and substituting YOLOv8/YOLO11 for YOLO26.

## Locations

- Local repo: `/Users/neardws/Documents/sigmastar`
- Build server: `neardws@192.168.31.211`
- Server workspace: `~/sigmastar-yolo26n`
- Server artifacts: `~/sigmastar-yolo26n/artifacts/yolo26n/`
- Server logs: `~/sigmastar-yolo26n/logs/`

## Server Environment

- Hostname: `ubun`
- Kernel: `Linux 6.14.0-37-generic`
- Architecture: `x86_64`
- Python: `3.12.3`
- Docker: `29.1.3`
- Cross compiler: `arm-linaro-linux-uclibcgnueabihf-gcc (crosstool-NG 1.24.0) 9.1.0`
- SGS toolchain version file: `VERSION = '1.3.8_verified_26042315'`

The workspace contains extracted SDK, project, uClibc cross compiler, and SGS IPU Toolchain. Large artifacts remain on the server and are intentionally not committed.

## Model Export

Official source route: Ultralytics `YOLO("yolo26n.pt")`, which downloaded from the Ultralytics assets release during the first load.

Python environment on the server:

```bash
cd ~/sigmastar-yolo26n
python3 -m venv .venv-yolo26
. .venv-yolo26/bin/activate
pip install ultralytics onnx onnxruntime onnxslim pillow opencv-python-headless numpy
```

The fixed test image is the Ultralytics package asset:

- `bus.jpg`
- Size: `137419` bytes
- SHA256: `c02019c4979c191eb739ddd944445ef408dad5679acab6fd520ef9d434bfbc63`

PyTorch inference on that image produced 5 detections:

| Index | Class | Confidence | Box `xyxy` |
| --- | --- | ---: | --- |
| 0 | bus | 0.9236 | `[0.0, 229.37, 806.1, 757.09]` |
| 1 | person | 0.9126 | `[222.47, 404.94, 345.41, 861.64]` |
| 2 | person | 0.9055 | `[47.69, 399.32, 239.35, 903.02]` |
| 3 | person | 0.8701 | `[670.68, 391.53, 809.81, 878.98]` |
| 4 | person | 0.5345 | `[0.13, 556.69, 60.0, 870.1]` |

Exported ONNX variants:

| Artifact | Output Shape | SHA256 |
| --- | --- | --- |
| `yolo26n.pt` | n/a | `9b09cc8bf347f0fc8a5f7657480587f25db09b34bf33b0652110fb03a8ad4fef` |
| `yolo26n.onnx` | `[1, 300, 6]` | `9fe3058874b753510b01f153fbfdc648062567e7d9907f8f313a126c8bb18647` |
| `yolo26n_simplified.onnx` | `[1, 300, 6]` | `615baf69dd83b3cb7691d8933d81b7d3607b87377c2afd3ab2c18b4806b3a33c` |
| `yolo26n_raw.onnx` | `[1, 84, 8400]` | `27df8137c4624b49ed43ba4a7501daa766c71553400645bcad292ad67eb3bd8a` |
| `yolo26n_raw_resize_sizes.onnx` | `[1, 84, 8400]` | `34c373000e962654a0c96f6bdf1849762b3815844689bb32485a6b8b70497813` |
| `yolo26n_raw_resize_sizes_sgs.onnx` | `[1, 84, 8400]` | `c7e8f56ab0aa459a24a19c66eaa9a9ece554f3fd49a968e1e468d16bf9635189` |

`yolo26n_raw_resize_sizes.onnx` keeps a standards-checkable ONNX graph and was compared against `yolo26n_raw.onnx` with ONNX Runtime on a fixed random input. The max absolute output difference was `0.0`.

`yolo26n_raw_resize_sizes_sgs.onnx` is an SGS-specific variant that leaves the `Resize` scale input empty and supplies the static size input. It exists because the SGS parser has a boolean-array bug when both constant `scales` and `sizes` are present.

Repro script:

```bash
# from /Users/neardws/Documents/sigmastar on the Mac
rsync -av scripts/ neardws@192.168.31.211:~/sigmastar-yolo26n/scripts/

# on neardws@192.168.31.211
cd ~/sigmastar-yolo26n
. .venv-yolo26/bin/activate
python scripts/export_yolo26n_onnx.py --out-dir artifacts/yolo26n
```

## SGS Input Config

Current server file: `~/sigmastar-yolo26n/work/yolo26n/input_config.ini`

```ini
[INPUT_CONFIG]
inputs=images;
training_input_formats=RGB;
input_formats=YUV_NV12;
mean_red=0;
mean_green=0;
mean_blue=0;
std_value=255;
input_layout_train=NCHW;
input_layout_rt=NCHW;

[OUTPUT_CONFIG]
outputs=output0;

[CONV_CONFIG]
conv_type=ALL_UINT8;
```

This follows the planned board-friendly `YUV_NV12` direction, while keeping model export fixed at batch 1 and `640x640`.

## SGS Conversion Findings

The SGS toolchain package is usable enough to load Python modules under a Python 3.7 Docker image, but it is not currently producing a deployable `.img` for YOLO26n.

Docker image used on the server:

- `sigmastar-sgs-py37:local`
- Base: `python:3.7-bullseye`
- Key Python packages: `tensorflow==1.14.0`, `onnx==1.8.1`, `onnxruntime==1.7.0`, `numpy==1.19.5`

Important package observations:

- `SGS_converter.py` rejects default SDK versions `1` and `Q_0` before useful CLI `soc_version` handling.
- `calibrator_custom.set_soc_version("SSC8627")` returns `SSC8627`, but does not update `calibrator_custom.versions.VERSION`; `get_sdk_version()` remains `1`.
- Forcing `calibrator_custom.versions.VERSION = "SSC8627.0.0"` prints `Not Found version: SSC8627.0.0` and fails early on `Transpose`.
- `DirectoryDescription.txt` mentions `CompilerConfigS.yaml` and `IpuConfigS.ini`; the original extracted `cfg/` did not include them, so the server work copy added them from `CompilerConfig.yaml` and `ipu_config.ini`.
- `calibrator_custom.set_soc_version("I31")` did not update `calibrator_custom.versions.VERSION` in this package.
- Runtime loader strings show `py_wrapper1`, but no obvious loadable `py_wrapperI31`.

Conversion attempts:

| Attempt | Result |
| --- | --- |
| End-to-end ONNX `[1,300,6]` | Failed on `TopK`: `onnx Topk is only supported in other branch!!!` |
| Raw ONNX with `--soc_version SSC8627` | Stayed on SDK `1` path and failed on YOLO26 attention `MatMul` |
| Forced `SSC8627.0.0` path | Not mapped by converter: `Not Found version: SSC8627.0.0`; then `Transpose` unsupported |
| Raw ONNX `[1,84,8400]`, default SDK `1` path | Failed on YOLO26 attention `MatMul`: `the first and second dimension of the left operand are greater than 1 is not supported!` |
| Forced `I31.0.0` path | Entered I31 branch, then hit schema mismatch: missing `BufferAddSize` in `tflite1_14` |
| Forced I31 plus `Resize` static-size patch | Progressed further, then hit missing SGS schema functions |
| Forced I31 plus broad `tflite_sgs` to `tflite1_14` schema mapping | ONNX conversion reached 100%, generated `Debug_yolo26n_raw_resize_sizes_sgs_i31_float.sim` |
| Convert generated Debug model to float `.sim` | Failed: `No support version name.` when using I31, and C++ schema assertion when trying default debug conversion |

Generated experimental Debug artifact:

- `Debug_yolo26n_raw_resize_sizes_sgs_i31_float.sim`
- Size: `10127936` bytes
- SHA256: `511dd823093e10485776d73d18b07f323118dbd4a6592283402823273fdce196`

The checked-in `scripts/sgs_i31_debug_convert.py` was synced to the server and reproduced the same SHA256 as `Debug_yolo26n_script_repro.sim`; log: `logs/yolo26n-script-repro-debug.log`.

The Debug artifact is not a deployable board model. Treat it as evidence that ONNX parsing can be pushed through only with compatibility shims; do not deploy it to the board.

Experimental reproduction script:

```bash
# inside the Docker container with ~/sigmastar-yolo26n mounted at /work
cd /work/SGS_IPU_Toolchain_v1.3.8
. ./cfg_env.sh
python /work/scripts/sgs_i31_debug_convert.py \
  --model-file /work/artifacts/yolo26n/yolo26n_raw_resize_sizes_sgs.onnx \
  --input-config /work/work/yolo26n/input_config.ini \
  --output-file /work/artifacts/yolo26n/yolo26n_raw_resize_sizes_sgs_i31_float.sim \
  --soc-version SSC8627
```

When running inside the Docker container, mount `~/sigmastar-yolo26n` at `/work` and sync this repo's `scripts/` directory to `~/sigmastar-yolo26n/scripts/` first.

## Board Deployment Status

Board deployment was not attempted because no deployable YOLO26n `.img` exists yet.

Useful known board constraints from the serial baseline:

- `/customer` has about `18.4MB` free.
- Ethernet should be used for files; do not transfer model files over serial.
- Existing board tools include `tftp`, `wget`, `nc`, `tar`, `gzip`, `xz`, `md5sum`, and `sha256sum`.

The project package already includes IFLIEGEN detection models under:

```text
project/board/ifliegen/dla_file/ipu_net/det/
```

Example bundled model sizes are small enough for `/customer`:

- `sdy36s.img`: `671744` bytes
- `sdy36l.img`: `3104768` bytes
- `sdy48l.img`: `3481600` bytes

The existing sample source is:

```text
sdk/verify/sample_code/source/ifliegen/dla/det_demo/
```

## Next Action

Ask SigmaStar/CoMake for the correct SGS IPU Toolchain package or exact conversion settings for `SSC8627`. Specifically ask for:

- Correct internal SGS version name for `SSC8627`.
- Matching Python pywrapper/runtime backend for `SSC8627`.
- Whether this package is expected to include `CompilerConfigS.yaml` and `IpuConfigS.ini`.
- Whether YOLO26-style attention `MatMul` is supported by the intended IPU branch.
- The official route from Debug model to float/fixed `.sim` and final `.img`.

After a real `.img` exists, continue with:

1. Compile or reuse the smallest IFLIEGEN DLA/IPU runner.
2. Check final `.img` and runner sizes against `/customer`.
3. Deploy over Ethernet to `/customer/yolo26n/`.
4. Run one image and archive model/input/output checksums plus serial logs.

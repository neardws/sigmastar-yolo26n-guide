# Sigmastar IFLIEGEN YOLO26n 板端部署指南

这个仓库整理了一条已经实测跑通的离线部署路径：把官方 `YOLO26n` 导出为 ONNX，使用 Sigmastar SGS IPU Toolchain 生成 IFLIEGEN 板端可加载的 `IG02` 离线模型，再通过最小 `MI_IPU_Invoke` runner 在板端完成单图推理。

本仓库只保存文档、脚本和小型验证图表。厂商 SDK、SGS IPU Toolchain、模型权重、ONNX、`.sim`、`.img`、COCO 数据集和板端输出二进制都不放进 Git。

## 当前结论

已验证的目标板：

| 项目 | 值 |
| --- | --- |
| 板卡 | IFLIEGEN |
| SoC | SSC8627 |
| IPU runtime | `mi_ipu` lib/driver `v1.0.7` |
| 板端 ABI | armhf glibc 2.30 |
| 模型容器 | `IG02` |
| 模型版本 | `I31.0.6_verified_26042818` |
| 输入 | `images`, `640x640`, NV12, 614400 bytes |
| 输出 | `output0`, FP32 `[300,6]`, 7200 bytes |

验证结果：

| 维度 | 结果 |
| --- | --- |
| 单图推理 | `bus.jpg` 可在板端完成 `MI_IPU_Invoke` |
| 单图一致性 | Board / ONNX / PyTorch 均输出 5 个检测，类别一致 |
| COCO 小样本精度 | Board `AP=0.4098`, `AP50=0.5579`，固定 `N=500`, `seed=8627` |
| 离线 IPU 时延 | 长测均值 `19.172 ms`，约 `52.16 FPS` |
| 部署体积 | 模型 3.50 MiB，runner 约 22 KiB |

![YOLO26n board detections](docs/yolo26n-offline/figures/2026-06-29-yolo26n_detection_overlay.png)

## 适用范围

这份指南只覆盖离线单图推理：

```text
图片 -> letterbox 640x640 -> NV12 -> MI_IPU_Invoke -> output0 [300,6] -> 主机侧解码
```

暂不覆盖：

- 摄像头输入
- SCL/VIF/VENC 管线接入
- RTSP
- 屏幕显示
- 叠框 UI
- 固件烧录
- 修改启动分区

先把离线模型跑通，再接实时视频管线。这样问题边界最小。

## 仓库结构

```text
.
├── configs/yolo26n/input_config_nv12.ini
├── scripts/
│   ├── export_yolo26n_onnx.py
│   ├── yolo26n_sgs26042818_convert.sh
│   ├── yolo26n_sgs_convert.sh
│   ├── build_yolo26n_runner.sh
│   ├── prepare_yolo26n_nv12.py
│   ├── compare_yolo26n_board_output.py
│   ├── evaluate_yolo26n_coco_subset.py
│   └── make_yolo26n_result_visuals.py
├── tools/
│   ├── yolo26n_offline_runner.c
│   └── ipu_model_probe.c
└── docs/
    ├── board-baseline/
    └── yolo26n-offline/
```

核心脚本：

| 文件 | 用途 |
| --- | --- |
| `scripts/export_yolo26n_onnx.py` | 导出官方 `YOLO26n` ONNX，并生成旧 SGS 路线需要的 Resize/head-split 变体 |
| `scripts/yolo26n_sgs26042818_convert.sh` | 推荐路线：使用 `SGS_IPU_Toolchain_26042818` 生成 IFLIEGEN 可加载 `IG02` 模型 |
| `scripts/yolo26n_sgs_convert.sh` | 历史路线：复现旧 `SGS_IPU_Toolchain_v1.3.8` 的 `SGSI` 输出，不作为板端目标路线 |
| `scripts/prepare_yolo26n_nv12.py` | 把 JPG/PNG 转成 runner 输入需要的 `640x640 NV12` 二进制 |
| `scripts/build_yolo26n_runner.sh` | 交叉编译最小板端 runner |
| `tools/yolo26n_offline_runner.c` | 最小板端 `MI_IPU_Invoke` 程序 |
| `scripts/compare_yolo26n_board_output.py` | 解码板端 `output0 [300,6]`，并与 ONNX/PyTorch 对齐 |
| `scripts/evaluate_yolo26n_coco_subset.py` | 固定 COCO val2017 子集评估 |

## 准备材料

你需要自己从板卡或厂商渠道取得以下材料，并放在工作目录中。它们不属于本仓库内容。

```text
SGS_IPU_Toolchain_26042818.zip
Ifliegen_ILSSV02C11/SourceCode/sdk-Ifliegen_ILSSV02C11.tar.gz
Ifliegen_ILSSV02C11/SourceCode/project-Ifliegen_ILSSV02C11.tar.gz
```

如果要编译板端 runner，还需要一个能产出 armhf glibc 2.30 兼容 ELF 的交叉编译环境。实测可行路线是：

```text
arm-linux-gnueabihf-gcc + board-compatible glibc 2.30 sysroot
```

不要用默认 Ubuntu 24.04 armhf sysroot 直接链接板端程序，它可能生成依赖 `GLIBC_2.34` 的二进制，而当前板端是 glibc 2.30。

## 一键路线概览

以下命令假设你的工作目录是：

```bash
mkdir -p ~/sigmastar-yolo26n
cd ~/sigmastar-yolo26n
git clone https://github.com/neardws/sigmastar-yolo26n-guide.git repo
cd repo
```

把厂商包放在 `~/sigmastar-yolo26n`，不要放进 `repo/`：

```bash
cd ~/sigmastar-yolo26n
unzip SGS_IPU_Toolchain_26042818.zip
tar -xJf SGS_IPU_Toolchain_26042818/SGS_IPU_Toolchain_26042818.tar.xz
tar -xzf Ifliegen_ILSSV02C11/SourceCode/project-Ifliegen_ILSSV02C11.tar.gz
```

导出 ONNX：

```bash
cd ~/sigmastar-yolo26n/repo
python3 -m venv .venv-yolo26
. .venv-yolo26/bin/activate
pip install ultralytics onnx onnxruntime onnxslim pillow opencv-python-headless numpy
python scripts/export_yolo26n_onnx.py --out-dir ../artifacts/yolo26n
```

转换为 IFLIEGEN `IG02` 离线模型：

```bash
cd ~/sigmastar-yolo26n/repo
TOOLCHAIN_DIR=../SGS_IPU_Toolchain_26042818 \
MODEL_FILE=../artifacts/yolo26n/yolo26n.onnx \
WORK_DIR=../work/yolo26n_sgs26042818_one2one \
LOG_DIR=../logs/yolo26n_sgs26042818_one2one \
CALIB_IMAGES=../artifacts/yolo26n/bus.jpg \
bash scripts/yolo26n_sgs26042818_convert.sh
```

成功后应得到：

```text
../work/yolo26n_sgs26042818_one2one/yolo26n_640x640.img
```

生成单图 NV12 输入：

```bash
python scripts/prepare_yolo26n_nv12.py \
  --image ../artifacts/yolo26n/bus.jpg \
  --output ../work/yolo26n_sgs26042818_one2one/bus_640x640_nv12.bin
```

编译 runner：

```bash
PROJECT_DIR=../project \
SYSROOT=../gcc-linaro-9.1.0-2020.07-x86_64_arm-linux-gnueabihf/arm-linux-gnueabihf/libc \
bash scripts/build_yolo26n_runner.sh
```

输出默认在：

```text
tools/bin/yolo26n_offline_runner_glibc230
```

把三个文件放到板端同一目录：

```text
yolo26n_640x640.img
bus_640x640_nv12.bin
yolo26n_offline_runner_glibc230
```

板端运行：

```sh
cd /customer/yolo26n
LD_LIBRARY_PATH=/config/lib ./yolo26n_offline_runner_glibc230 \
  yolo26n_640x640.img \
  bus_640x640_nv12.bin \
  yolo26n_output_bus.bin
```

成功输出应包含：

```text
MI_IPU_GetOfflineModeStaticInfo ok
MI_SYS_Init ok
MI_IPU_CreateDevice ok
MI_IPU_CreateCHN ok
MI_IPU_GetInOutTensorDesc ok
input_name=images input_size=614400 format=1 layout=0
output_name=output0 output_size=7200 format=5 layout=0
MI_IPU_Invoke ok
wrote_output_bytes=7200
```

## 详细步骤

### 1. 确认板端 runtime

先确认板端不是另一个运行时版本。至少记录：

```sh
cat /proc/mi_modules/mi_ipu/module_version_file
cat /proc/mi_modules/mi_ipu/debug_hal/version
cat /proc/mi_modules/mi_ipu/debug_hal/freq
uname -a
cat /proc/cpuinfo
```

本仓库实测板端：

```text
Sgs Module version: project_commit.e011565 sdk_commit.d0b70b1 sdklinux_commit.f3e02de build_time.2026-04-09_18-22-02
lib version: v1.0.7
driver version: v1.0.7
chipidx 18, revision 1
```

如果你的板端 `mi_ipu`、model header、SoC family 或 glibc 版本不同，不要直接套用最终 `.img` 结论。脚本仍可参考，但最终产物必须重新上板验证。

### 2. 导出官方 YOLO26n

`scripts/export_yolo26n_onnx.py` 做三件事：

1. 用 Ultralytics 加载官方 `yolo26n.pt`。
2. 导出默认 one-to-one ONNX：`output0 [1,300,6]`。
3. 额外导出 raw/head-split 变体，用于复现旧工具链问题。

推荐板端路线使用：

```text
artifacts/yolo26n/yolo26n.onnx
```

这个模型的输出已经是端到端检测结果，不需要 NMS：

```text
[x1, y1, x2, y2, score, class_id]
```

坐标位于 `640x640` letterbox 后的输入图坐标系中，后处理时需要反 letterbox 回原图。

### 3. 转换为 IG02 模型

IFLIEGEN 板端 runtime 接受的是 `IG02` 容器，版本字符串以 `I31` 开头。旧 `SGS_IPU_Toolchain_v1.3.8` 生成的是 `SGSI` 容器，板端会在 `MI_IPU_GetOfflineModeStaticInfo` 阶段直接拒绝。

推荐使用：

```text
SGS_IPU_Toolchain_26042818
--soc_version ifliegen
```

脚本：

```bash
bash scripts/yolo26n_sgs26042818_convert.sh
```

默认参数：

| 环境变量 | 默认值 | 说明 |
| --- | --- | --- |
| `TOOLCHAIN_DIR` | `./SGS_IPU_Toolchain_26042818` | 新版 SGS IPU Toolchain 路径 |
| `MODEL_FILE` | `./artifacts/yolo26n/yolo26n.onnx` | one-to-one YOLO26n ONNX |
| `INPUT_CONFIG` | `configs/yolo26n/input_config_nv12.ini` | NV12 输入和 FP32 输出配置 |
| `PREPROCESS` | `scripts/yolo26n_preprocess.py` | 校准预处理 |
| `WORK_DIR` | `work/yolo26n_sgs26042818_one2one` | 产物目录 |
| `LOG_DIR` | `logs/yolo26n_sgs26042818_one2one` | 日志目录 |
| `SOC_VERSION` | `ifliegen` | IFLIEGEN 目标 |
| `QUANT_LEVEL` | `L5` | 量化等级 |
| `CALIB_IMAGES` | 自动寻找 `bus.jpg`，找不到则要求显式传入 | 校准图片 |

输出：

```text
yolo26n_float.sim
yolo26n_fixed.sim
yolo26n_640x640.img
checksums.txt
```

转换成功不等于板端成功。必须上板跑 `MI_IPU_GetOfflineModeStaticInfo` 和 `MI_IPU_Invoke`。

### 4. 编译最小 runner

`tools/yolo26n_offline_runner.c` 只做最小闭环：

1. 读取 `.img`。
2. 调 `MI_IPU_GetOfflineModeStaticInfo`。
3. 创建 IPU device/channel。
4. 查询输入输出 tensor。
5. 读取一个 NV12 输入。
6. 调一次或多次 `MI_IPU_Invoke`。
7. 写出原始 `output0`。

它不做 camera、SCL、JPEG 解码、NMS、画框或显示。

编译脚本：

```bash
PROJECT_DIR=../project \
SYSROOT=../gcc-linaro-9.1.0-2020.07-x86_64_arm-linux-gnueabihf/arm-linux-gnueabihf/libc \
bash scripts/build_yolo26n_runner.sh
```

如果你的 SDK release 路径不同，可以显式指定：

```bash
CC=arm-linux-gnueabihf-gcc \
PROJECT_DIR=/path/to/project \
SYSROOT=/path/to/arm-linux-gnueabihf/libc \
MI_LIB=/path/to/mi_libs/dynamic \
SGS_LIB=/path/to/sgs_common_libs/dynamic \
OUT=tools/bin/yolo26n_offline_runner_glibc230 \
bash scripts/build_yolo26n_runner.sh
```

### 5. 生成 NV12 输入

板端模型输入是 `640x640` NV12，不是 JPEG。先在主机侧把图片转成输入 tensor：

```bash
python scripts/prepare_yolo26n_nv12.py \
  --image bus.jpg \
  --output bus_640x640_nv12.bin
```

输出大小应为：

```text
640 * 640 * 3 / 2 = 614400 bytes
```

脚本会打印 letterbox 参数，例如：

```text
image_shape=810x1080
letterbox_scale=0.592592593
pad_left=80
pad_top=0
wrote_bytes=614400
```

这些参数用于把板端输出坐标映射回原图。

### 6. 上传到板端

任选一种传输方式。网络可用时推荐 `scp`、`rsync`、`wget` 或 `tftp`，不要用串口传模型。

板端目录示例：

```sh
mkdir -p /customer/yolo26n
cd /customer/yolo26n
```

需要放进去：

```text
yolo26n_640x640.img
yolo26n_offline_runner_glibc230
bus_640x640_nv12.bin
```

建议上传后在板端校验：

```sh
sha256sum yolo26n_640x640.img yolo26n_offline_runner_glibc230 bus_640x640_nv12.bin
ls -lh
```

### 7. 板端运行

单次推理：

```sh
cd /customer/yolo26n
chmod +x yolo26n_offline_runner_glibc230
LD_LIBRARY_PATH=/config/lib ./yolo26n_offline_runner_glibc230 \
  yolo26n_640x640.img \
  bus_640x640_nv12.bin \
  yolo26n_output_bus.bin
```

带性能循环：

```sh
LD_LIBRARY_PATH=/config/lib ./yolo26n_offline_runner_glibc230 \
  yolo26n_640x640.img \
  bus_640x640_nv12.bin \
  yolo26n_perf_output.bin \
  1000 100
```

这里 `1000` 是正式计时次数，`100` 是 warmup 次数。

### 8. 解码并对齐输出

把 `yolo26n_output_bus.bin` 拿回主机后：

```bash
python scripts/compare_yolo26n_board_output.py \
  --board-output yolo26n_output_bus.bin \
  --image bus.jpg \
  --onnx artifacts/yolo26n/yolo26n.onnx \
  --weights artifacts/yolo26n/yolo26n.pt \
  --conf 0.25 \
  --limit 10
```

实测摘要：

```text
detections board=5 onnx=5 pytorch=5
board_vs_onnx: pairs=5 max_box_px=8.340 mean_box_px=2.258 max_score=0.048955 class_mismatch=0
board_vs_pytorch_iou_matched: pairs=5 max_box_px=7.633 mean_box_px=1.972 max_score=0.039710 class_mismatch=0
```

## 旧工具链为什么不行

旧 `SGS_IPU_Toolchain_v1.3.8` 并非完全没用。它可以把经过 head-split patch 的 YOLO26n raw graph 编到 `.img`，但输出容器是 `SGSI`：

```text
header: 53 47 53 49
ascii:  SGSI
```

IFLIEGEN 板端 `libmi_ipu.so` 期待的是 `IG02`：

```text
header: 49 47 30 32
ascii:  IG02
```

板端错误：

```text
Model not recognized!!! This model is not SGS offline model
MI_IPU_GetOfflineModeStaticInfo failed: ret=54 hex=0x36
```

不要把 `SGSI` 文件前四个字节改成 `IG02`。两种容器的 header、版本字段、section 布局都不同，header-only patch 不是可行路线。

旧包还缺少新版 IFLIEGEN 路线需要的关键组件，例如完整 `I31` runtime/backend。新版 `26042818` 包中能看到：

```text
libs/x86_64/I31/libCompiler.so
libs/x86_64/I31/libsgs_simulator.so
Scripts/calibrator_custom/py_libs/py_wrapperI31...
cfg/CompilerConfigS.yaml
cfg/IpuConfigS.ini
bin/I31/ipu_lfw.bin
```

这就是推荐改用 `SGS_IPU_Toolchain_26042818 + --soc_version ifliegen` 的原因。

## 评估复现

安装 Python 依赖后可跑基础自检：

```bash
python3 scripts/prepare_yolo26n_nv12.py --self-test
python3 scripts/compare_yolo26n_board_output.py --self-test
python3 scripts/make_yolo26n_result_visuals.py --self-test
python3 scripts/evaluate_yolo26n_coco_subset.py --self-test
bash -n scripts/yolo26n_sgs26042818_convert.sh
bash -n scripts/build_yolo26n_runner.sh
```

COCO 子集评估：

```bash
python scripts/evaluate_yolo26n_coco_subset.py \
  --data-dir data/coco2017 \
  --out-dir work/yolo26n_eval/coco_n500 \
  --onnx artifacts/yolo26n/yolo26n.onnx \
  --weights artifacts/yolo26n/yolo26n.pt \
  --n 500 \
  --seed 8627 \
  --board-host root@YOUR_BOARD_IP \
  --board-key ~/.ssh/id_rsa
```

渲染图表：

```bash
python scripts/make_yolo26n_result_visuals.py \
  --perf-log work/yolo26n_eval/perf/yolo26n_perf_long.log \
  --perf-logs \
    work/yolo26n_eval/perf/yolo26n_perf_short1.log \
    work/yolo26n_eval/perf/yolo26n_perf_short2.log \
    work/yolo26n_eval/perf/yolo26n_perf_short3.log \
    work/yolo26n_eval/perf/yolo26n_perf_long.log \
  --board-output work/yolo26n_sgs26042818_one2one/yolo26n_output_bus_board.bin \
  --image .venv-yolo26/lib/python3.12/site-packages/ultralytics/assets/bus.jpg \
  --onnx artifacts/yolo26n/yolo26n.onnx \
  --weights artifacts/yolo26n/yolo26n.pt \
  --metrics-json work/yolo26n_eval/coco_n500/metrics.json \
  --error-examples work/yolo26n_eval/coco_n500/board_error_examples.json \
  --out-dir work/yolo26n_eval/visuals \
  --conf 0.25
```

![YOLO26n COCO AP](docs/yolo26n-offline/figures/2026-06-29-yolo26n_coco_ap.png)

![YOLO26n latency distribution](docs/yolo26n-offline/figures/2026-06-29-yolo26n_latency_distribution.png)

## 常见问题

### 可以直接用 YOLOv8n 教程吗？

只能借用部署模式，不能把模型替换成 YOLOv8n。YOLO26n 的 one-to-one 输出是 `[300,6]`，raw one-to-many 输出是 `[84,8400]`，转换和后处理都要按 YOLO26n 验证。

### 应该用 one-to-one 还是 one-to-many？

本仓库推荐 one-to-one，也就是 `yolo26n.onnx -> output0 [300,6]`。它不需要 NMS，板端输出更小，CPU 后处理压力也低。

one-to-many `[84,8400]` 更接近传统 YOLO 输出，但还需要类别筛选和 NMS。官方工具链文档也提示 one-to-many 后处理会带来较高 CPU 占用。

### 为什么输入用 NV12？

目标是后续能接板端图像管线。离线单图阶段先在主机侧生成 NV12 文件，runner 只负责把这个输入拷进 IPU tensor。这样能把模型/runtime 问题和图像管线问题分开。

### 为什么输出是 FP32？

`configs/yolo26n/input_config_nv12.ini` 中设置了：

```ini
dequantizations = TRUE;
```

因此板端输出 tensor 是 FP32 `[300,6]`。如果关闭反量化，输出格式和解码脚本都要同步改。

### runner 为什么不直接画框？

离线 bring-up 阶段最小 runner 更稳。它只验证 IPU runtime、输入输出 tensor 和 invoke。坐标还原、对齐 PyTorch/ONNX、画框和评估都放在主机侧脚本里。

### 看到 `Model version doesn't match this platform` 怎么办？

说明 `.img` 的容器或版本和板端 runtime 不匹配。先检查：

```bash
xxd -l 64 yolo26n_640x640.img
strings yolo26n_640x640.img | head
```

IFLIEGEN 当前目标应是 `IG02` + `I31.*`。如果是 `SGSI`，说明你走到了旧 v1.3.8 路线。

### 为什么仓库不放 `.img`？

`.img` 是工具链产物，可能受厂商授权、工具链版本和目标板 runtime 绑定。公开仓库只放复现脚本和验证记录。

## 详细记录

关键过程记录：

- [板端串口基线](docs/board-baseline/2026-06-26-ifliegen-serial.md)
- [板端 IPU runtime 基线](docs/board-baseline/2026-06-26-ifliegen-ipu-runtime.md)
- [旧 SGSI 模型被拒绝的证据](docs/yolo26n-offline/2026-06-26-ig02-packaging-blocker.md)
- [首次 IFLIEGEN YOLO26n invoke 成功记录](docs/yolo26n-offline/2026-06-29-ifliegen-yolo26n-invoke.md)
- [Board / ONNX / PyTorch 输出对齐](docs/yolo26n-offline/2026-06-29-output0-decode-alignment.md)
- [分层评估报告](docs/yolo26n-offline/2026-06-29-yolo26n-evaluation-suite.md)

## 许可证和第三方材料

本仓库代码和文档按 MIT License 发布。厂商 SDK、SGS IPU Toolchain、Ultralytics 权重、COCO 数据集和板端固件/库文件不包含在本许可证范围内，请按各自来源的授权使用。

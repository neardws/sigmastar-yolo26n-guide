---
header-includes:
  - \usepackage{graphicx}
---

# YOLO26n 分层评估报告

## 结论

当前 YOLO26n 已经能在 IFLIEGEN 板端通过离线 IPU 路径完成单图推理。本报告只保留关键流程和实验结果，用作后续对外汇报或继续优化的基线。

本次评估范围是离线推理：

```text
NV12 输入 -> MI_IPU_Invoke -> output0 [300,6] -> 解码和反 letterbox
```

不包含摄像头、SCL、RTSP、显示叠框或端到端实时链路。

## 模型转换流程

整体流程如下：

1. 使用官方 `yolo26n.pt` 导出 ONNX，保留 `output0 [1,300,6]` 输出。
2. 使用新版 `SGS_IPU_Toolchain_26042818`，按 `ifliegen` / `I31.0.6_verified_26042818` 目标生成板端可加载的 `IG02` 离线模型。
3. 在板端使用最小 runner 加载 `.img`，输入固定为 `640x640` NV12，输出为 `output0 [300,6]` FP32。
4. 在服务器侧对板端输出做正式解码和反 letterbox，并与 ONNX、PyTorch 参考结果对齐。
5. 使用 COCO val2017 固定子集计算 Ground Truth 指标，避免只用 `bus.jpg` 的 5 个检测框当作模型精度。

## 测试设置

| 项目 | 设置 |
| --- | --- |
| 板端设备 | Sigmastar IFLIEGEN |
| SoC | SSC8627 |
| IPU runtime | `mi_ipu` v1.0.7 |
| 模型输入 | `640x640` NV12 |
| 模型输出 | `output0 [300,6]` FP32 |
| COCO 子集 | val2017，固定 `seed=8627` |
| 正式精度子集 | `N=500` |
| 性能测试 | 3 组 `1000+100`，1 组 `10000+100` |

## 实验结果

### 转换一致性

`bus.jpg` 只作为转换一致性检查，不作为模型精度结论。

| 路径 | `conf >= 0.25` 检测数 | 说明 |
| --- | ---: | --- |
| Board | 5 | 板端 IPU 离线模型 |
| ONNX | 5 | 同一导出模型 |
| PyTorch | 5 | 原始 `yolo26n.pt` |

三条路径检测数量一致，类别无错配。

单图检测可视化：

\begin{center}
\includegraphics[width=0.48\linewidth]{docs/yolo26n-offline/figures/2026-06-29-yolo26n_detection_overlay.png}
\end{center}

### COCO 精度

正式小型 benchmark 使用 COCO val2017 固定 `N=500` 子集。

| 路径 | AP | AP50 | AP75 | AP-small | AP-medium | AP-large |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Board | 0.4098 | 0.5579 | 0.4542 | 0.2084 | 0.4538 | 0.5952 |
| ONNX | 0.4292 | 0.5773 | 0.4717 | 0.2421 | 0.4691 | 0.6277 |
| PyTorch | 0.4254 | 0.5748 | 0.4645 | 0.2366 | 0.4642 | 0.6335 |

板端与参考结果的差异：

| 对比 | AP | AP50 | AP75 |
| --- | ---: | ---: | ---: |
| Board - PyTorch | -0.0157 | -0.0170 | -0.0103 |
| Board - ONNX | -0.0195 | -0.0195 | -0.0176 |

COCO AP 对比：

\begin{center}
\includegraphics[width=0.68\linewidth]{docs/yolo26n-offline/figures/2026-06-29-yolo26n_coco_ap.png}
\end{center}

### 时延与稳定性

| 测试组 | 样本数 | Mean ms | Median ms | P95 ms | P99 ms | Max ms | FPS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| short1 | 1,000 | 19.199 | 19.111 | 20.125 | 24.669 | 25.739 | 52.09 |
| short2 | 1,000 | 19.184 | 19.099 | 20.124 | 23.633 | 25.992 | 52.13 |
| short3 | 1,000 | 19.112 | 19.105 | 19.837 | 21.226 | 24.138 | 52.32 |
| long | 10,000 | 19.172 | 19.094 | 20.091 | 23.758 | 27.518 | 52.16 |

三组短测均值波动为 `0.087 ms`，约为平均值的 `0.45%`。长测均值为 `19.172 ms`，约 `52.16 FPS`。

时延分布和组间稳定性：

\begin{center}
\includegraphics[width=0.68\linewidth]{docs/yolo26n-offline/figures/2026-06-29-yolo26n_latency_distribution.png}
\end{center}

\begin{center}
\includegraphics[width=0.68\linewidth]{docs/yolo26n-offline/figures/2026-06-29-yolo26n_latency_boxplot.png}
\end{center}

### 资源占用

| 项目 | 大小 |
| --- | ---: |
| 离线模型文件 | 3.50 MiB |
| 板端 runner | 21.8 KiB |
| `variable_buffer_size` | 1.57 MiB |
| 输入 tensor buffer | 600 KiB |
| 输出 tensor buffer | 7.0 KiB |
| runtime tensor/buffer 合计 | 2.16 MiB |

长测过程中，runner RSS 从 `1,216 KiB` 增至约 `1,332 KiB`，系统 `MemAvailable` 从 `23,320 KiB` 下降到 `23,160 KiB`。RSS 只代表进程视角，IPU runtime 的模型 buffer 仍以 `variable_buffer_size` 等字段为准。

资源占用曲线：

\begin{center}
\includegraphics[width=0.68\linewidth]{docs/yolo26n-offline/figures/2026-06-29-yolo26n_resource_profile.png}
\end{center}

### 误检漏检样例

下图选取 COCO 子集中板端错误较多的样例。蓝色实线为板端检测，金色虚线为 COCO Ground Truth。

COCO 错误样例：

\begin{center}
\includegraphics[width=0.58\linewidth]{docs/yolo26n-offline/figures/2026-06-29-yolo26n_coco_error_examples.png}
\end{center}

## 结果小结

| 维度 | 结果 |
| --- | --- |
| 功能验证 | 板端可加载 `IG02` 模型并输出 `output0 [300,6]` |
| 单图一致性 | Board / ONNX / PyTorch 均为 5 个检测，类别无错配 |
| COCO 精度 | Board `AP=0.4098`，`AP50=0.5579` |
| 离线 IPU 时延 | 长测均值 `19.172 ms`，约 `52.16 FPS` |
| 资源占用 | 模型 3.50 MiB，runtime buffer 约 2.16 MiB |

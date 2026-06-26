# IFLIEGEN IPU Runtime Baseline

Captured on 2026-06-26 from the board serial console. Commands were read-only.

## Why This Matters

The board-side IPU library validates offline model compatibility at load time. The deployed `.img` must therefore match this board's IPU runtime, not only the public SoC name `SSC8627`.

Useful vendor question if conversion keeps failing:

```text
For SSC8627 / IFLIEGEN, board reports chipidx 18 revision 1, mi_ipu v1.0.7,
project_commit.e011565 sdk_commit.d0b70b1 sdklinux_commit.f3e02de
build_time.2026-04-09_18-22-02. Which SGS IPU Toolchain VERSION/runtime
mapping and model target should be used?
```

## Summary

- SoC target from project context: `SSC8627`
- Device-tree model: `IFLIEGEN`
- IPU character device: `/dev/mi_ipu`
- IPU driver node: `/sys/class/mi/mi_ipu`
- IPU hardware nodes: `/sys/devices/soc0/ipu_ff`, `/sys/devices/soc0/ipu_ss`
- Kernel module: `mi_ipu`
- Loaded IPU dependency route: `mi_ipu` is used by `mi_isp`
- IPU HAL library version: `v1.0.7`
- IPU driver version: `v1.0.7`
- IPU clock during capture: `600MHz`
- Available IPU clocks: `900`, `840`, `800`, `700`, `600`, `500 MHz`
- Kernel log chip hint: `chipidx 18, revision 1`
- No deployed `.img` model was found under `/config` or `/customer`

## Runtime Files

| Path | Size | SHA256 |
| --- | ---: | --- |
| `/config/lib/libmi_ipu.so` | `46808` | `0950679d1ba93f17c161089483c76467000a01effc8830ae08ad7ccd11adc09c` |
| `/config/modules/4.9.84/mi_ipu.ko` | `127848` | `38101adcbf520830eba314ebf1bf234c99dd19fc587f7db020b98577e96f0409` |
| `/config/lib/libsgsalgo_det.so` | `83996` | `dc10f2d87c84f8b1330ce87ccf16864ec2067a80790249863d765e954198f59f` |
| `/config/lib/libsgsalgo_dt.so` | `223692` | `454d8f8cac9703c5ddf5141fbfb2daac488fc91653f0afc03094052c6f6a8edc` |
| `/config/lib/libsgsalgo_fr.so` | `264792` | `e2ddedb8b8b805d2f2bb15b2ee3a78b66a59e179dfb2a4283303ab48f41b66a5` |
| `/config/lib/libsgsalgo_lpr.so` | `256528` | `9eec887f262e4a9bb65e6c4bdd316a76deadde0d1d5978e2f24c5ce89460909f` |
| `/config/dla/ipu_lfw.bin` | `0` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |

`/config/dla/ipu_lfw.bin` exists but is empty on this board. Several IFLIEGEN preview JSON files point `FW_PATH` at this path, so do not assume the board already has a usable standalone IPU LFW file.

## Version Strings

`strings /config/lib/libmi_ipu.so` shows that the loader checks model/runtime compatibility:

```text
Model version: %s
Model version: %s doesn't match this platform
Sgs Module mi_ipu version: project_commit.e011565 sdk_commit.d0b70b1 sdklinux_commit.f3e02de build_time.2026-04-09_18-22-02
```

`/proc/mi_modules/mi_ipu/module_version_file`:

```text
Sgs Module version: project_commit.e011565 sdk_commit.d0b70b1 sdklinux_commit.f3e02de build_time.2026-04-09_18-22-02
```

`/proc/mi_modules/mi_ipu/debug_hal/version`:

```text
lib version: v1.0.7
driver version: v1.0.7
```

## IPU Runtime State

`/proc/mi_modules/mi_ipu/debug_hal/freq`:

```text
Current CLK: 600000000
Supported CLK:
900000000
840000000
800000000
700000000
600000000
500000000
```

`/proc/mi_modules/mi_ipu/mi_ipu0`:

```text
ChnNum 48
EnChnNum 0
PassNum 1
InPortNum 1
OutPortNum 1
```

`/sys/class/mi/mi_ipu/uevent`:

```text
DEVNAME=mi_ipu
```

`/sys/devices/soc0/ipu_ff/uevent` and `/sys/devices/soc0/ipu_ss/uevent` report:

```text
OF_COMPATIBLE_0=sgs,ipu_ff
OF_COMPATIBLE_0=sgs,ipu_ss
```

## Kernel Log Hints

Filtered `dmesg` excerpts:

```text
[drv_clk_ipupll_init] ipupll already init, skip
module [ipu] init
mi ipu debug init success
client [678] connected, module:ipu
chipidx 18, revision 1
chipidx 18, revision 1, max user channel 16
Sgs Module version: project_commit.e011565 sdk_commit.d0b70b1 sdklinux_commit.f3e02de build_time.2026-04-09_18-22-02
Version : MVX4##I###g#######KL_LX409##[BR:g]#XVM
```

## Other Board Clues

The loaded sensor module is:

```text
drv_ss_gc8613_mipi_20260420
```

This is not needed for offline image inference, but it is useful if the scope later changes to camera input.

## Impact On YOLO26n Work

- The converter/runtime mapping problem should be solved against `chipidx 18 revision 1` and `mi_ipu v1.0.7`, not only the public name `SSC8627`.
- Because no deployed `.img` exists on the board, we cannot infer the required model version from an existing board model.
- Because `libmi_ipu.so` contains a model-version mismatch check, a successfully generated `.img` still needs board validation before writing a custom runner.
- Because `/config/dla/ipu_lfw.bin` is empty, the existing sample path must be tested before assuming firmware packaging is complete.

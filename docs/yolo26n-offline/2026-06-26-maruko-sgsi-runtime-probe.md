# 2026-06-26 Maruko SGSI Runtime Probe

## Summary

Tested the Maruko/i6c `SGSI` runtime as a temporary, non-invasive runtime
override on the IFLIEGEN board.

Result: it does not provide a usable path for the current YOLO26n `.img`.

With direct runtime file loading, Maruko `libmi_ipu.so` failed before parsing:

```text
CamFsOpen with invalidate flags, please use CAM_FS_O_ flag
Open /customer/yolo26n/yolo26n_640x640.img FAIL
error: fail to read model file /customer/yolo26n/yolo26n_640x640.img
MI_IPU_GetOfflineModeStaticInfo failed: ret=8 hex=0x8
```

After switching the probe to use `SerializedReadFunc`, the IFLIEGEN control
model worked, proving the callback path is valid. The Maruko runtime then read
the YOLO26n file but rejected the parsed metadata:

```text
Error: model's u32TotalBatchNumTypes exceed limit: 640, 10
MI_IPU_GetOfflineModeStaticInfo failed: ret=25 hex=0x19
```

This means the Maruko `SGSI` runtime is not compatible with the current SGS
v1.3.8-generated YOLO26n `SGSI` image, or at least not compatible enough to
reach tensor descriptors on this board.

## Network Status

The board Ethernet link was down during this probe:

```text
/sys/class/net/eth0/carrier: 0
/sys/class/net/eth0/operstate: down
dmesg: [emac_phy_link_adjust] EMAC Link Down
```

The build server could ping `192.168.31.230`, but ARP showed a different MAC:

```text
192.168.31.230 dev enp5s0 lladdr 98:e2:55:68:25:63
```

The IFLIEGEN board reports MAC `00:11:22:33:44:55`, so that ping target was not
the board. Runtime libraries and the updated probe were transferred over serial
with base64.

## Transferred Files

Board directory:

```text
/customer/yolo26n/maruko_sgsi_runtime/
```

Runtime library checksums on board:

```text
e6db2e0881ff125b5fcd280ed7af25847f132cfbe368f1a1873c0928bd114ff7  libmi_common.so
2e6f1c88e21796c4fa050b9b2df0f6de9b2baa9dc7bfb93e330deb7b96ca3143  libmi_ipu.so
98a27d386937e702e735fed72cb198b2406a006d745c4c4b02f3778fa18da2c1  libmi_sys.so
```

The second line above is intentionally repeated below with the verified full
hash because the serial log wrapped long paths:

```text
2e6f1c88e21796c4fa050b9b2df0f6de9b2baa9dc7bfb93e330deb7b96ca3143  maruko_sgsi_runtime/libmi_ipu.so
```

Updated callback probe:

```text
/customer/yolo26n/ipu_model_probe_readcb_glibc230
sha256: f75b8f344a6120bfb4ff0ee44057e1dbf43a27d2032bcbba2f893d0db013dfb4
```

YOLO26n model:

```text
/customer/yolo26n/yolo26n_640x640.img
sha256: 5eeb7af3c8935b036d0bb7e0b8dd6bb8a0cc5506dcab42e397b9be2290591aa1
```

## Probe Change

`tools/ipu_model_probe.c` now uses a `SerializedReadFunc` callback for
`MI_IPU_GetOfflineModeStaticInfo` and `MI_IPU_CreateCHN`.

The callback returns `0` on a complete read and `-1` on failure. Returning the
byte count is incorrect for this API and causes both the IFLIEGEN and Maruko
runtimes to return `ret=8`.

## Control Result

Command:

```sh
cd /customer/yolo26n
LD_LIBRARY_PATH=/config/lib \
  ./ipu_model_probe_readcb_glibc230 /customer/yolo26n/fr_cos256.img
```

Result:

```text
MI_IPU_GetOfflineModeStaticInfo ok
static.variable_buffer_size=0
static.offline_model_size=16384
static.batch_mode=0 total_batch_types=2 subnet_num=1 ipu_work_mode=3 model_type=1
MI_SYS_Init ok
MI_IPU_CreateDevice ok
MI_IPU_CreateCHN ok
MI_IPU_GetInOutTensorDesc ok
inputs=2 outputs=2
MI_IPU_DestroyCHN ok
MI_IPU_DestroyDevice ok
MI_SYS_Exit ok
CODEX_IFLIEGEN_READCB_V2_CONTROL_DONE:0
```

This confirms the callback probe is valid with the board's own runtime and SDK
`IG02` model.

## Maruko Runtime Result

Command:

```sh
cd /customer/yolo26n
LD_LIBRARY_PATH=/customer/yolo26n/maruko_sgsi_runtime:/config/lib \
  ./ipu_model_probe_readcb_glibc230 /customer/yolo26n/yolo26n_640x640.img
```

Result:

```text
model=/customer/yolo26n/yolo26n_640x640.img
mi_ipu_api=mi_ipu_version_1.000 header=v1.0.2
Error: model's u32TotalBatchNumTypes exceed limit: 640, 10
MI_IPU_GetOfflineModeStaticInfo failed: ret=25 hex=0x19
CODEX_MARUKO_READCB_V2_DONE:1
```

## Conclusion

The Maruko runtime experiment is exhausted for now:

- It must not be installed into `/config/lib`.
- It does not make the current YOLO26n `SGSI` image board-loadable.
- The failure moved from file-open handling to model metadata parsing, which is
  enough to show this runtime/image combination is not compatible.

The remaining clean path is still to obtain the IFLIEGEN/SSC8627 `IG02` /
`I31.*` conversion package or exact OpenDLA `CHIP_LIST` mapping from the vendor.

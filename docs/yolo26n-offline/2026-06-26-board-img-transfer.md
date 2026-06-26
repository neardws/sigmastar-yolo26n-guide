# 2026-06-26 Board Image Transfer

## Summary

Transferred the generated YOLO26n SGS offline model to the IFLIEGEN board over Ethernet.

## Network

The board Ethernet link came up after plugging in the cable:

```text
eth0: <BROADCAST,MULTICAST,UP,LOWER_UP>
carrier: 1
operstate: up
```

The board was temporarily moved from `192.168.1.30/24` to the server subnet:

```sh
ifconfig eth0 192.168.31.230 netmask 255.255.255.0 up
route del default 2>/dev/null || true
route add default gw 192.168.31.1 eth0 2>/dev/null || true
```

Ping to the build server succeeded:

```text
192.168.31.230 -> 192.168.31.211: 2 packets transmitted, 2 packets received, 0% packet loss
```

## Source

Server file:

```text
~/sigmastar-yolo26n/work/yolo26n_headsplit3/yolo26n_640x640.img
```

Server SHA256:

```text
5eeb7af3c8935b036d0bb7e0b8dd6bb8a0cc5506dcab42e397b9be2290591aa1
```

## Transfer

Temporary server command:

```sh
cd ~/sigmastar-yolo26n/work/yolo26n_headsplit3
python3 -m http.server 8000 --bind 0.0.0.0
```

Board command:

```sh
mkdir -p /customer/yolo26n
cd /customer/yolo26n
wget -O yolo26n_640x640.img http://192.168.31.211:8000/yolo26n_640x640.img
sha256sum yolo26n_640x640.img
```

## Result

Board file:

```text
/customer/yolo26n/yolo26n_640x640.img
```

Board size:

```text
11.3M
```

Board SHA256:

```text
5eeb7af3c8935b036d0bb7e0b8dd6bb8a0cc5506dcab42e397b9be2290591aa1
```

Board storage after transfer:

```text
/customer: 46.3M total, 36.1M used, 10.1M available, 78% used
```

The temporary HTTP server was stopped after transfer.

## Next Step

Use the existing IFLIEGEN DLA/IPU sample path to confirm that the board runtime accepts this `.img` before writing a custom offline runner.

Follow-up result is archived in [../board-baseline/2026-06-26-ifliegen-model-probe.md](../board-baseline/2026-06-26-ifliegen-model-probe.md):

- The board runtime accepts an SDK `IG02` model (`fr_cos256.img`) and returns tensor descriptors.
- The current YOLO26n artifact has an `SGSI` header and fails `MI_IPU_GetOfflineModeStaticInfo` with `ret=54 hex=0x36`.
- Runner work should stay paused until YOLO26n is repackaged as a runtime-accepted offline model.

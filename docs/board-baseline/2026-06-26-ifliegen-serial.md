# IFLIEGEN Sigmastar Board Serial Baseline

Captured on 2026-06-26 from macOS over a Waveshare CP2102 USB-to-UART adapter.

## Connection

- Serial device: `/dev/cu.usbserial-0001`
- Baud rate: `115200`
- Format: `8N1`
- Console prompt observed: `/ #`
- Adapter identified by macOS as `CP2102 USB to UART Bridge Controller` from `Silicon Labs`

## Summary

- Device-tree model: `IFLIEGEN`
- Kernel: `Linux 4.9.84 #61 SMP PREEMPT Thu Jun 18 15:20:41 CST 2026`
- Architecture: `armv7l`
- CPU: 2 x ARMv7 Processor rev 5, hardware reported as `SGS Soc (Flattened Device Tree)`
- BusyBox: `v1.20.2`, built `2023-09-27 17:40:26 CST`
- Userland ABI: glibc 2.30, loader `/lib/ld-linux-armhf.so.3`
- Visible RAM: `44752 kB`
- Root filesystem: read-only `squashfs`, mounted at `/`
- Writable volumes: `/config` and `/customer` on UBIFS
- NAND: 128 MiB SLC NAND reported by kernel log
- Network: `eth0` configured as `192.168.1.30/24`, MAC `00:11:22:33:44:55`, link state includes `NO-CARRIER`
- Board time during capture: `Thu Jan 1 00:08:51 UTC 1970`, so RTC/system time was not set
- IPU runtime details from the same board are archived separately in [2026-06-26-ifliegen-ipu-runtime.md](2026-06-26-ifliegen-ipu-runtime.md)

## Raw Excerpts

### Kernel

```text
Linux (none) 4.9.84 #61 SMP PREEMPT Thu Jun 18 15:20:41 CST 2026 armv7l GNU/Linux
Linux version 4.9.84 (aaron@ubuntu) (gcc version 9.1.0 (GCC) ) #61 SMP PREEMPT Thu Jun 18 15:20:41 CST 2026
```

### CPU

```text
processor       : 0
model name      : ARMv7 Processor rev 5 (v7l)
BogoMIPS        : 10.50
Features        : half thumb fastmult vfp edsp thumbee neon vfpv3 tls vfpv4 idiva idivt vfpd32 lpae evtstrm
CPU implementer : 0x41
CPU architecture: 7
CPU variant     : 0x0
CPU part        : 0xc07
CPU revision    : 5

processor       : 1
model name      : ARMv7 Processor rev 5 (v7l)
BogoMIPS        : 10.50
Features        : half thumb fastmult vfp edsp thumbee neon vfpv3 tls vfpv4 idiva idivt vfpd32 lpae evtstrm
CPU implementer : 0x41
CPU architecture: 7
CPU variant     : 0x0
CPU part        : 0xc07
CPU revision    : 5

Hardware        : SGS Soc (Flattened Device Tree)
Revision        : 0000
Serial          : 0000000000000000
```

### Memory

```text
MemTotal:          44752 kB
MemFree:           14688 kB
MemAvailable:      24540 kB
Buffers:            1800 kB
Cached:             9776 kB
SwapCached:            0 kB
Active:             4580 kB
Inactive:           7836 kB
```

### Boot Command Line

```text
ubi.mtd=ubia,2048 ubi.mtd=rootfs,2048 ubi.block=1,0 root=/dev/ubiblock1_0 rootfstype=squashfs ro init=/linuxrc LX_MEM=0x7FE0000 mma_heap=mma_heap_name0,miu=0,sz=0x5000000 mma_memblock_remove=1 cma=2M mtdparts=nand0:1920k@1280k(BOOT),1920k(BOOT_BAK),256k(ENV),5m(KERNEL),5m(KERNEL_BACKUP),6m(rootfs),1m(MISC),108288k(ubia)
```

### MTD Partitions

```text
dev:    size   erasesize  name
mtd0: 001e0000 00020000 "BOOT"
mtd1: 001e0000 00020000 "BOOT_BAK"
mtd2: 00040000 00020000 "ENV"
mtd3: 00500000 00020000 "KERNEL"
mtd4: 00500000 00020000 "KERNEL_BACKUP"
mtd5: 00600000 00020000 "rootfs"
mtd6: 00100000 00020000 "MISC"
mtd7: 069c0000 00020000 "ubia"
```

### Filesystems

```text
Filesystem                Size      Used Available Use% Mounted on
/dev/root                 1.9M      1.9M         0 100% /
ubi0:miservice           16.5M      5.9M     10.6M  36% /config
ubi0:customer            46.3M     27.9M     18.4M  60% /customer

/dev/root on / type squashfs (ro,relatime)
ubi0:miservice on /config type ubifs (rw,relatime)
ubi0:customer on /customer type ubifs (rw,relatime)
```

### Network

```text
1: lo: <LOOPBACK> mtu 65536 qdisc noop qlen 1
    link/loopback 00:00:00:00:00:00 brd 00:00:00:00:00:00
2: eth0: <NO-CARRIER,BROADCAST,MULTICAST,UP> mtu 1500 qdisc pfifo_fast qlen 1000
    link/ether 00:11:22:33:44:55 brd ff:ff:ff:ff:ff:ff
    inet 192.168.1.30/24 brd 192.168.1.255 scope global eth0
```

### Kernel Log Hints

```text
Brought up 2 CPUs
CPU: All CPU(s) started in SVC mode.
nand: 128 MiB, SLC, erase size: 128 KiB, page size: 2048, OOB size: 128
8 cmdlinepart partitions found on MTD device nand0
ubi0: attached mtd7 (name "ubia", size 105 MiB)
ubi0: good PEBs: 842, bad PEBs: 4, corrupted PEBs: 0
```

## Notes

- The console periodically printed `[INFO]:ST_Common_Pause[71]: press q to exit` during capture.
- Sending `q` at the shell returned `-/bin/sh: q: not found`, so that message appears to come from another running process or log source rather than the active shell.
- Commands used were read-only: `date`, `uname`, `/proc/*` reads, `df`, `mount`, `ip addr`, `ps`, and filtered `dmesg`.
- Later model-probe work confirmed that board-side executables must be glibc/armhf compatible. uClibc-built binaries fail to start because `/lib/ld-uClibc.so.0` is not present.

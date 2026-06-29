# 2026-06-29 IFLIEGEN LAN SSH

## Summary

Configured the board to allow LAN SSH access without needing the serial console
after boot.

## Persistent Boot Change

The read-only root filesystem runs `/etc/init.d/rcS`, which calls
`/customer/demo.sh` when present. The persistent change is therefore limited to
the writable `/customer/demo.sh`.

Current network startup line:

```sh
ifconfig eth0 192.168.31.240;route add default gw 192.168.31.1 eth0
```

Added SSH startup block:

```sh
# codex-lan-ssh: start LAN SSH access without touching read-only rootfs.
if [ -x /customer/ssh/sbin/sshd ]; then
    mkdir -p /var/empty /var/run
    netstat -ltn 2>/dev/null | grep -q ':22 ' || \
        LD_LIBRARY_PATH=/customer/ssh/lib:${LD_LIBRARY_PATH:-} \
        /customer/ssh/sbin/sshd -f /customer/ssh/etc/sshd_config
fi
```

Backup before the edit:

```text
/customer/demo.sh.bak-codex-lan-ssh
```

## SSH Auth

The bundled OpenSSH is old:

```text
OpenSSH_5.6p1, OpenSSL 1.0.2u 20 Dec 2019
```

It needs old RSA host/user key compatibility flags from modern SSH clients.
Authorized keys are stored in:

```text
/customer/ssh/etc/authorized_keys
```

`/customer/ssh/etc/sshd_config` now includes:

```text
PermitRootLogin yes
PubkeyAuthentication yes
AuthorizedKeysFile /customer/ssh/etc/authorized_keys
StrictModes no
```

## Verification

Board state:

```text
eth0 inet 192.168.31.240/24
default gw 192.168.31.1
sshd listening on 0.0.0.0:22
```

From the build server on `192.168.31.211`:

```text
PING 192.168.31.240: 2 packets transmitted, 2 received, 0% packet loss
Connection to 192.168.31.240 22 port [tcp/ssh] succeeded
```

Key login test:

```sh
ssh -i ~/.ssh/sigmastar_ifliegen_rsa \
  -o HostKeyAlgorithms=+ssh-rsa,ssh-dss \
  -o PubkeyAcceptedAlgorithms=+ssh-rsa \
  root@192.168.31.240 'hostname; id; ip addr show eth0 | sed -n "1,4p"'
```

Result:

```text
uid=0(root) gid=0(root) groups=0(root)
inet 192.168.31.240/24 brd 192.168.31.255 scope global eth0
```

The login prints a harmless warning because `/home/root` does not exist:

```text
Could not chdir to home directory /home/root: No such file or directory
```

## Client Command

From a modern client in the `192.168.31.0/24` LAN, use:

```sh
ssh -i ~/.ssh/id_rsa \
  -o HostKeyAlgorithms=+ssh-rsa,ssh-dss \
  -o PubkeyAcceptedAlgorithms=+ssh-rsa \
  root@192.168.31.240
```

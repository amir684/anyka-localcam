# LocalCam — de-cloud an Anyka AK3918 Wi-Fi camera

Turn a cheap **Anyka AK3918EV330** Wi-Fi IP camera into a fully **local,
cloud-free** device: it joins your Wi-Fi on its own, serves **RTSP + ONVIF** for
your NVR, hosts its own **web dashboard**, keeps a **passwordless dev shell**
over the network, and has the Chinese **GooLink cloud app killed** — all
surviving reboots, with **nothing proprietary replaced**.

> This is done on **your own hardware**. It keeps the stock image pipeline
> (the ISP/encoder are proprietary and can't be rebuilt) and just *piggybacks*
> a tiny launcher onto it. Fully reversible — you keep a byte-exact flash backup.

**Status:** persistence verified across cold reboots on a sensorless unit
(Wi-Fi + web + RTSP/ONVIF + GooLink-killed all autonomous). Live video and
battery calibration are pending a unit with a sensor/battery attached — the
hooks for both are already in place.

---

## What you get

| Feature | Detail |
|---|---|
| Autonomous Wi-Fi | Joins your AP at boot via `/rom/config/wifi.json` |
| RTSP / ONVIF | Stock `onvifd` — RTSP :554, ONVIF :8999 (point your NVR at ONVIF) |
| Web dashboard | `http://<camera-ip>/` — device info, services, live snapshot, ADC/battery |
| Dev shell | Passwordless root telnet on **:2323** (`telnet <camera-ip> 2323`) |
| No cloud | GooLink `p2papp` is killed and kept dead |
| Reversible | Full 8 MiB flash backup; recovery via U-Boot or an SPI clip |

## How it works

The stock boot runs `/system/bin/ipcam.sh` (inside the read-only `system.dat`
squashfs). We append **two lines** to it with a one-time repack:

```sh
# --- LocalCam persistence hook ---
telnetd -l /bin/sh -p 2323 &
[ -x /rom/rc.user ] && /rom/rc.user &
```

Everything else lives in **`/rom`** (the writable jffs2 partition) as
[`rc.user`](firmware/rc.user) + [`www/`](firmware/www) — so after the one repack
you can change behaviour forever just by editing `/rom/rc.user` over telnet, **no
re-flash needed**. `rc.user` waits for Wi-Fi, disables the RTL8188 power-save,
starts the web server, and keeps `p2papp` dead.

## Hardware (this board)

- **SoC** Anyka AK3918EV330 (ARM926EJ-S, ARMv5TEJ), Linux 4.4.192, BusyBox 1.24.1
- **Flash** SPI-NOR FM25Q64, 8 MiB. Partitions: UBOOT / ENV / ENVBK / DTB /
  KERNEL / **ROOTFS** (mtd5, squashfs, ro) / **DATA** (mtd6, jffs2, rw → `/rom`)
- **Sensor** SOI JX-H63 (720p) — MIPI
- **Wi-Fi** RTL8188FTV over USB (`8188fu.ko`), 2.4 GHz only
- **U-Boot** 2013.10.0 — **unlocked**, autoboot prompt `anyka$`
- `system.dat` = squashfs 4.0, **xz**, 64 KiB block (match these on repack)

## Install

See **[docs/INSTALL.md](docs/INSTALL.md)** for the full step-by-step. In short:

1. **Back up all flash first** (`docs/INSTALL.md` §1) and verify the md5s.
2. Pull the unit's own `system.dat`, run
   [`tools/build_system_dat.sh`](tools/build_system_dat.sh) to add the hook.
3. Write the new `system.dat` back to `/rom`, drop in `rc.user`, `www/`,
   `wifi.json`, reboot.

## Moving files to/from the camera

Serial is fine for commands and small files, but **unreliable for megabytes**.
The reliable path (see INSTALL §4) is over Wi-Fi with the **camera as a netcat
server** and the PC pushing:

```sh
# on the camera:   nc -l -p 9100 > /rom/system.dat.new
# on the PC:       python tools/tcp_send.py <camera-ip> 9100 system_new.dat
```

Two gotchas learned the hard way:
- **RTL8188 power-save** drops *inbound* TCP when the link is idle — `rc.user`
  disables it (`en_fwps`); until then, generate traffic or expect cold-connect timeouts.
- A corporate **proxy/zero-trust agent on the PC** (e.g. Zscaler) can hijack
  *camera→PC* connections. The *PC→camera* direction (camera as server) avoids it.

## Battery / ADC

The SoC's SAR-ADC is exposed at `/sys/bus/iio/devices/iio:device0` with three
channels. The dashboard shows all three live (raw + volts). One channel is the
battery through a divider — calibrate it once with a multimeter and drop a
[`config/battery.conf`](config/battery.conf.example) in `/rom/config/`; the
dashboard then shows a real % + voltage. See INSTALL §6.

## Repo layout

```
firmware/rc.user         launcher on /rom (edit freely, no re-flash)
firmware/www/index.html  the dashboard
firmware/www/httpd.sh    tiny HTTP handler (tcpsvd CGI); /api/state, /api/adc
tools/anyka_serial.py    UART console tool (catch U-Boot, shell, send)
tools/build_system_dat.sh  repack system.dat with the hook (WSL/Linux)
tools/tcp_send.py        push a file to the camera-as-nc-server over Wi-Fi
tools/pull_file.py / push_big.py   serial fallback transfer (small files)
tools/onvif_snap.py      query ONVIF GetSnapshotUri
config/*.example         wifi.json / battery.conf templates
docs/INSTALL.md          full procedure
docs/RECOVERY.md         un-brick / restore stock
```

## Safety & recovery

- **Never** `saveenv` in U-Boot — keep every `bootargs` change to one boot.
- **Never** write flash until your full backup is verified byte-for-byte.
- If a bad `system.dat` won't mount, boot `init=/bin/sh` from U-Boot and write
  the original back, or restore the dump with a CH341A + SOIC-8 clip.
  See [docs/RECOVERY.md](docs/RECOVERY.md).

## License

MIT — see [LICENSE](LICENSE). Not affiliated with Anyka or GooLink. Use on
hardware you own.

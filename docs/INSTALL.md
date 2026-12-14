# LocalCam — full install procedure

Works on a bare **AK3918EV330** unit. Read it through once before starting.
You need: the camera's **UART** on a USB-TTL adapter (3.3 V), a PC with Python +
`pyserial`, and **WSL or Linux** with `squashfs-tools` for the one repack.

Conventions: `anyka$` = U-Boot prompt, `#`/`~ #` = root shell, `CAM` = the
camera's IP on your LAN.

---

## 0. Connect & talk to the UART

```sh
pip install pyserial
python tools/anyka_serial.py monitor      # watch it boot; Ctrl-C to stop
```
Default port is `COM31` — override with `--port` or `ANYKA_PORT`.

## 1. Back up ALL flash (do this first, verify it)

Catch U-Boot, then boot a one-time root shell (never `saveenv`):

```sh
python tools/anyka_serial.py interrupt --secs 12   # power-cycle as this starts
python tools/anyka_serial.py send "printenv"       # save bootargs/bootcmd
```
Append `init=/bin/sh` to the real bootargs and boot (one line, keep mtdparts/mem):
```
setenv bootargs console=ttySAK0,115200n8 root=/dev/mtdblock5 rootfstype=squashfs init=/bin/sh ${mtdparts} ${mem} ${memsize}
run read_kernel; bootm ${loadaddr} - ${fdtcontroladdr}
```
At the `#` shell, dump every MTD to an SD card (FAT) or over serial:
```sh
mount -t proc proc /proc; mount -t sysfs sysfs /sys
mkdir -p /mnt; mount /dev/mmcblk0p1 /mnt      # SD card
for i in 0 1 2 3 4 5 6; do cat /dev/mtd$i > /mnt/mtd$i.bin; done
sync; md5sum /mnt/mtd*.bin
```
Copy the dumps to the PC and **verify the md5s match**. Keep them forever.
A CH341A + SOIC-8 clip on the FM25Q64 is the hardware recovery path.

## 2. Bring up the environment in the root shell

```sh
mount -t tmpfs tmpfs /tmp; mkdir -p /tmp/ipc/log /tmp/www
mount -t jffs2 /dev/mtdblock6 /rom
mount -t squashfs /rom/system.dat /system
mount -t squashfs /rom/usr.dat   /usr
ifconfig lo 127.0.0.1 up
echo 0 > /proc/sys/kernel/printk           # quiet the console
```

## 3. Bring up Wi-Fi by hand (only needed in init=/bin/sh)

```sh
/system/modules/ko/usb_hcd.sh install      # USB host
/system/bin/gpio_test out 0 5 0            # power the Wi-Fi module
sleep 2; lsusb | grep f179                 # expect 0bda:f179 (Realtek)
modprobe cfg80211; insmod /system/custom/ko/8188fu.ko
ifconfig wlan0 up
printf 'ctrl_interface=/tmp/wpa_ctrl\nnetwork={\n\tssid="YOUR_SSID"\n\tpsk="YOUR_PSK"\n\tscan_ssid=1\n}\n' > /tmp/wpa.conf
/system/custom/bin/wpa_supplicant -Dwext -iwlan0 -c/tmp/wpa.conf -B
sleep 6
echo 0 > /proc/net/rtl8188fu/wlan0/en_fwps     # kill power-save (important!)
ifconfig wlan0 CAM netmask 255.255.255.0 up    # or run udhcpc with a script
route add default gw <gateway>
```

## 4. Get the unit's system.dat to the PC, repack, send it back

**Pull** (camera is the server, PC connects — reliable direction):
```sh
# camera:
nc -l -p 9100 < /rom/system.dat
# PC: receive it (any nc, or:)  python - <<'PY'
import socket; s=socket.socket(); s.connect(("CAM",9100))
open("system.dat","wb").write(b"".join(iter(lambda:s.recv(65536),b"")))
PY
md5sum system.dat     # must equal the camera's `md5sum /rom/system.dat`
```

**Repack** with the hook (WSL/Linux, matches the original xz/64 KiB):
```sh
./tools/build_system_dat.sh system.dat system_new.dat
```

**Push** `system_new.dat` back (PC → camera, camera as nc server):
```sh
# camera:  nc -l -p 9100 > /tmp/system_up.dat
# PC:
python tools/tcp_send.py CAM 9100 system_new.dat
# camera: verify, then replace /rom/system.dat (it is loop-mounted, so release it):
md5sum /tmp/system_up.dat                      # == md5 of system_new.dat
kill $(ps | grep '[w]pa_supplicant' | awk '{print $1}')
umount /system
rm -f /rom/system.dat                          # frees space (/rom is tiny!)
cp /tmp/system_up.dat /rom/system.dat; sync
md5sum /rom/system.dat                          # verify again
```

> `/rom` has only a few hundred KB free, so you must `umount /system` and
> `rm` the old file before copying the new one in. The new file is the same
> size as the original.

## 5. Drop in the LocalCam files

Push these to `/rom` the same way (camera-as-nc-server + `tcp_send.py`):

```
firmware/rc.user        -> /rom/rc.user            (chmod +x)
firmware/www/index.html -> /rom/www/index.html
firmware/www/httpd.sh   -> /rom/www/httpd.sh       (chmod +x)
config/wifi.json        -> /rom/config/wifi.json   (your SSID + PSK)
```
Also enable ONVIF/RTSP if your unit ships it off:
```sh
# /rom/config/onvif_flag_info.ini  -> onvif_flag=1   (keep rtsp_port/onvif_port)
```
`sync`, then reboot (`reboot`, or power-cycle — your init=/bin/sh change was
one-shot, so it boots stock with the hook).

## 6. Verify (all over the network)

```sh
telnet CAM 2323                 # passwordless root shell
curl http://CAM/                # dashboard
curl http://CAM/api/state       # device JSON
```
Ports 554 (RTSP) + 8999 (ONVIF) should be open; point your NVR at
`http://CAM:8999/onvif/device_service`. On the dashboard the **Live** tile shows
the snapshot once a sensor is attached.

### Battery calibration
Open `telnet CAM 2323` and watch the ADC while the unit runs on battery:
```sh
for f in /sys/bus/iio/devices/iio:device0/in_voltage*_raw; do echo $f=$(cat $f); done
cat /sys/bus/iio/devices/iio:device0/in_voltage_scale   # volts per count
```
Find the channel that tracks the battery, measure the real pack voltage with a
multimeter, compute `DIV = Vpack / (raw*scale)`, then:
```sh
# /rom/config/battery.conf   (see config/battery.conf.example)
CH=2  DIV=2.0  VMIN=3.3  VMAX=4.2
```
Reboot (or re-run `rc.user`); the dashboard now shows battery % and voltage.

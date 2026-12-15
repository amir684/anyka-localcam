# Recovery / un-brick

Nothing here touches U-Boot or the kernel, so the camera stays recoverable as
long as U-Boot boots. The usual failure is a `system.dat` that won't mount
(wrong squashfs compressor/block size) — the stock boot then can't find
`/system`. Fix it by writing a good `system.dat` back.

## A. Restore system.dat from U-Boot init=/bin/sh (most cases)

1. Catch U-Boot and boot a one-time shell (see INSTALL §1).
2. Mount `/rom`:
   ```sh
   mount -t jffs2 /dev/mtdblock6 /rom
   ```
3. Get a known-good `system.dat` back onto the unit and into `/rom`:
   - the **original** you backed up, or a correctly re-packed one;
   - transfer it with the camera-as-nc-server method (INSTALL §4), or an SD card.
   ```sh
   umount /system 2>/dev/null
   rm -f /rom/system.dat
   cp /path/to/good/system.dat /rom/system.dat
   sync; md5sum /rom/system.dat
   ```
4. Reboot.

## B. Fix a bad Wi-Fi config (camera can't join, so can't be reached)

There is **no over-the-air AP fallback** (see the note in `rc.user`): if the saved
network is wrong or gone, the stock manager just keeps retrying it and the camera
never appears on your LAN. Recover over the serial console:

1. Catch U-Boot and boot a one-time shell (see INSTALL §1) — this is passwordless,
   unlike the stock serial `login` prompt.
2. Mount `/rom`:
   ```sh
   mount -t jffs2 /dev/mtdblock6 /rom
   ```
3. Write the correct network into `wifi.json` (keep it one line, exact quoting):
   ```sh
   printf '{"ssid":"YOUR_SSID","pwd":"YOUR_PSK","uuid":"cam"}' > /rom/config/wifi.json
   sync; cat /rom/config/wifi.json
   ```
4. Reboot. The camera joins the new network and comes back on your LAN.

Once it is reachable again you can also change networks from the dashboard's Wi-Fi
card (`GET /api/wifi`), which rewrites `wifi.json` and reboots to apply.

## C. Full chip restore with a CH341A + SOIC-8 clip (last resort)

If U-Boot itself is gone, clip onto the **FM25Q64** SPI-NOR and flash your full
8 MiB dump:

```sh
flashrom -p ch341a_spi -w full_8MB.bin     # or per-partition mtd*.bin concatenated
```

Power the board from the clip only if it's otherwise unpowered; never both.

## Notes

- `/rom` is small (a few hundred KB free). Always `rm` the old `system.dat`
  before `cp`-ing a new one, or you'll hit ENOSPC mid-write.
- Keep `init=/bin/sh` changes to a single boot — do **not** `saveenv`.
- The dashboard, `rc.user`, and `wifi.json` all live on `/rom` and can be
  re-pushed anytime over `telnet <ip> 2323` once the unit boots.

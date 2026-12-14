#!/bin/sh
# Tiny HTTP handler, one instance per connection via: tcpsvd 0.0.0.0 80 httpd.sh
IIO=/sys/bus/iio/devices/iio:device0
read req
set -- $req
path=$2
# split off any ?query
q=""
case "$path" in *\?*) q="${path#*\?}"; path="${path%%\?*}" ;; esac
f="/tmp/www$path"
ct="application/octet-stream"
case "$path" in
  /api/state)
    ct="application/json"; f="/tmp/www/state.json" ;;
  /api/rec)
    # recording status + control. query: set=on|off|toggle, autorec=on|off
    case "$q" in
      *set=on*)     : > /tmp/rec_on ;;
      *set=off*)    rm -f /tmp/rec_on ;;
      *set=toggle*) if [ -e /tmp/rec_on ]; then rm -f /tmp/rec_on; else : > /tmp/rec_on; fi ;;
    esac
    case "$q" in
      *autorec=on*)  : > /rom/config/autorec ;;
      *autorec=off*) rm -f /rom/config/autorec ;;
    esac
    REC=false; [ -e /tmp/rec_on ] && REC=true
    AUTO=false; [ -f /rom/config/autorec ] && AUTO=true
    SD=false; FREE=0; TOT=0
    if grep -q ' /mnt/s0 ' /proc/mounts 2>/dev/null; then
      SD=true
      set -- `df -m /mnt/s0 2>/dev/null | sed -n '2p'`
      TOT=${2:-0}; FREE=${4:-0}
    fi
    printf 'HTTP/1.0 200 OK\r\nContent-Type: application/json\r\nConnection: close\r\nAccess-Control-Allow-Origin: *\r\n\r\n'
    printf '{"recording":%s,"autorec":%s,"sd":%s,"free_mb":%s,"total_mb":%s}' "$REC" "$AUTO" "$SD" "$FREE" "$TOT"
    sleep 1; exit 0 ;;
  /api/wifi)
    # report / change the Wi-Fi the camera joins.
    # query: ssid=<b64url>&pwd=<b64url> -- the portal base64url-encodes both, so
    # an SSID with "&" or spaces survives the query untouched (busybox sed is too
    # weak for reliable URL-decoding; base64 -d is clean). SSIDs/passwords that
    # contain a literal " or \ are not supported (rare).
    nssid=""; npass=""
    case "$q" in *ssid=*) b="${q#*ssid=}"; b="${b%%&*}"
                 nssid=`printf '%s' "$b" | sed 's|-|+|g;s|_|/|g' | base64 -d 2>/dev/null` ;; esac
    case "$q" in *pwd=*)  b="${q#*pwd=}"; b="${b%%&*}"
                 npass=`printf '%s' "$b" | sed 's|-|+|g;s|_|/|g' | base64 -d 2>/dev/null` ;; esac
    applied=false
    if [ -n "$nssid" ]; then
      printf '{"ssid":"%s","pwd":"%s","uuid":"cam-amir-2"}' "$nssid" "$npass" > /rom/config/wifi.json
      printf '[{"ssid":"%s","pwd":"%s","enc":4,"preset":0,"dhcp":1}]' "$nssid" "$npass" > /rom/config/wifi_list.json
      sync; applied=true
      # apply AFTER the response is flushed. Restarting the networks app reloads
      # the Wi-Fi driver and reboots anyway if the dongle re-enumeration is slow,
      # so we just reboot cleanly: on boot the networks app reads the new
      # wifi.json and joins the new network.
      ( sleep 2; sync; reboot ) &
    fi
    CUR=`sed -n 's/.*"ssid"[ ]*:[ ]*"\([^"]*\)".*/\1/p' /rom/config/wifi.json 2>/dev/null`
    IP=`ifconfig wlan0 2>/dev/null | sed -n 's/.*inet addr:\([0-9.]*\).*/\1/p'`
    AP=false; grep -q '[h]ostapd' /proc/*/cmdline 2>/dev/null && AP=true
    printf 'HTTP/1.0 200 OK\r\nContent-Type: application/json\r\nConnection: close\r\nAccess-Control-Allow-Origin: *\r\n\r\n'
    printf '{"ssid":"%s","ip":"%s","ap":%s,"applied":%s}' "$CUR" "${IP:-}" "$AP" "$applied"
    sleep 1; exit 0 ;;
  /api/time)
    # report / set the clock. query: set=<unix-epoch-seconds>
    case "$q" in
      *set=*) e="${q#*set=}"; e="${e%%&*}"
              case "$e" in [0-9]*) date -s @"$e" >/dev/null 2>&1 ;; esac ;;
    esac
    NOW=`date +%s`; UTC=`TZ=UTC date '+%Y-%m-%d %H:%M:%S'`; LOC=`date '+%Y-%m-%d %H:%M:%S %Z'`
    printf 'HTTP/1.0 200 OK\r\nContent-Type: application/json\r\nConnection: close\r\nAccess-Control-Allow-Origin: *\r\n\r\n'
    printf '{"epoch":%s,"utc":"%s","local":"%s"}' "${NOW:-0}" "$UTC" "$LOC"
    sleep 1; exit 0 ;;
  /api/adc)
    # live SAR-ADC telemetry (raw counts + scale V/LSB)
    r0=`cat $IIO/in_voltage0_raw 2>/dev/null`
    r1=`cat $IIO/in_voltage1_raw 2>/dev/null`
    r2=`cat $IIO/in_voltage2_raw 2>/dev/null`
    sc=`cat $IIO/in_voltage_scale 2>/dev/null`
    printf 'HTTP/1.0 200 OK\r\nContent-Type: application/json\r\nConnection: close\r\nAccess-Control-Allow-Origin: *\r\n\r\n'
    printf '{"scale":%s,"ch":[%s,%s,%s]}' "${sc:-0}" "${r0:-0}" "${r1:-0}" "${r2:-0}"
    sleep 1; exit 0 ;;
  /|/index.html)
    ct="text/html"; f="/tmp/www/index.html" ;;
esac
if [ -f "$f" ]; then
  printf 'HTTP/1.0 200 OK\r\nContent-Type: %s\r\nConnection: close\r\n\r\n' "$ct"
  cat "$f"
else
  printf 'HTTP/1.0 404 Not Found\r\nConnection: close\r\n\r\n404'
fi
sleep 1

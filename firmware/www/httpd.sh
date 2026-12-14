#!/bin/sh
# Tiny HTTP handler, one instance per connection via: tcpsvd 0.0.0.0 80 httpd.sh
IIO=/sys/bus/iio/devices/iio:device0
read req
set -- $req
path=$2
f="/tmp/www$path"
ct="application/octet-stream"
case "$path" in
  /api/state)
    ct="application/json"; f="/tmp/www/state.json" ;;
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

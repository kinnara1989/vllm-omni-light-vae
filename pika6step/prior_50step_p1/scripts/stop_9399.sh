#!/usr/bin/env bash
# Stop any vllm serve bound to port 9399 (used between evidence variants).
# Lives in a script file so pkill -f cannot match the caller's own cmdline.
set -uo pipefail
pkill -TERM -f "vllm serve .*--port 9399" 2>/dev/null
for _ in $(seq 1 25); do
  code=$(curl -s -m 2 -o /dev/null -w "%{http_code}" http://127.0.0.1:9399/health 2>/dev/null || echo 000)
  [ "$code" != "200" ] && break
  sleep 2
done
pkill -KILL -f "vllm serve .*--port 9399" 2>/dev/null
sleep 3
code=$(curl -s -m 2 -o /dev/null -w "%{http_code}" http://127.0.0.1:9399/health 2>/dev/null || echo 000)
echo "9399 health after stop: $code"

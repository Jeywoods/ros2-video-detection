#!/bin/bash
set -eo pipefail
source /opt/ros/humble/setup.bash
# DDS только через wg0, unicast (скрипт из репозитория)
python3 /app/scripts/configure_dds.py
exec "$@"

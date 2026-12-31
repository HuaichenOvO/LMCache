#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Install zlib headers if missing in the cibuildwheel build container.
set -euo pipefail

if command -v apt-get >/dev/null; then
    if [[ "$(dpkg-query -W -f='${Status}' zlib1g-dev 2>/dev/null)" != "install ok installed" ]]; then
        apt-get update -qq
        apt-get install -y --no-install-recommends zlib1g-dev
    fi
elif command -v rpm >/dev/null; then
    if ! rpm -q --whatprovides zlib-devel >/dev/null; then
        dnf install -y zlib-devel
    fi
else
    echo "Install the zlib development package (>= 1.2.9) in the wheel builder" >&2
    exit 1
fi

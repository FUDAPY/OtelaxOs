#!/usr/bin/env bash
set -euo pipefail

echo "==> [04-cleanup] Cleaning package manager caches and temporary files"

if command -v dnf5 >/dev/null 2>&1; then
    dnf5 clean all
elif command -v dnf >/dev/null 2>&1; then
    dnf clean all
fi

rm -rf /tmp/* /var/tmp/* /var/cache/dnf /var/cache/libdnf5
mkdir -p /tmp /var/tmp
chmod 1777 /tmp /var/tmp

# Verify no proprietary Antigravity Hub or Microsoft VS Code binaries were bundled
if [[ -e /var/opt/antigravity ]] || [[ -x /usr/bin/code ]]; then
    echo "ERROR: Forbidden proprietary binary detected in image build." >&2
    exit 1
fi

# Verify Antigravity Hub symlink points to the expected first-boot target
if [[ "$(readlink /usr/bin/antigravity-hub || true)" != "/var/opt/antigravity/antigravity-hub" ]]; then
    echo "ERROR: /usr/bin/antigravity-hub symlink is missing or incorrect." >&2
    exit 1
fi

# Run bootc container lint
if command -v bootc >/dev/null 2>&1; then
    echo "==> [04-cleanup] Running bootc container lint"
    bootc container lint
else
    echo "WARNING: bootc binary not found in build environment; skipping bootc container lint." >&2
fi

echo "==> [04-cleanup] Cleanup completed"

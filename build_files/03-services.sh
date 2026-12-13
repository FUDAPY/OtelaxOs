#!/usr/bin/env bash
set -euo pipefail

echo "==> [03-services] Configuring system services"

# Disable conflicting display managers if present
CONFLICTING_DMS=(
    gdm.service
    sddm.service
    lightdm.service
    lxdm.service
    xdm.service
)

for dm in "${CONFLICTING_DMS[@]}"; do
    if systemctl list-unit-files "${dm}" >/dev/null 2>&1; then
        echo "==> [03-services] Disabling conflicting display manager: ${dm}"
        systemctl disable "${dm}" 2>/dev/null || true
    fi
done

# Enable core system services
systemctl enable greetd.service
systemctl enable podman.socket
systemctl enable NetworkManager.service
systemctl enable bluetooth.service

systemctl enable otelax-firstboot.service

# Ensure graphical target is the default boot target
systemctl set-default graphical.target

echo "==> [03-services] System services configuration completed"

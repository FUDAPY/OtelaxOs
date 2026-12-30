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
for svc in cups.service avahi-daemon.service; do
    if systemctl list-unit-files "${svc}" >/dev/null 2>&1; then
        systemctl enable "${svc}"
    fi
done

systemctl enable otelax-firstboot.service

# Ensure graphical target is the default boot target
systemctl set-default graphical.target

# Apply Otelax OS branding (os-release, Plymouth watermark, and initramfs)
if [[ -f /usr/lib/os-release ]]; then
    sed -i \
        -e 's/^NAME=.*/NAME="Otelax OS"/' \
        -e 's/^PRETTY_NAME=.*/PRETTY_NAME="Otelax OS 45"/' \
        -e 's/^DEFAULT_HOSTNAME=.*/DEFAULT_HOSTNAME="otelax"/' \
        -e 's|^HOME_URL=.*|HOME_URL="https://zetti.grupooh.online/"|' \
        -e 's/^LOGO=.*/LOGO=otelax-logo/' \
        /usr/lib/os-release
    if ! grep -q '^ID_LIKE=' /usr/lib/os-release; then
        printf 'ID_LIKE="fedora"\n' >> /usr/lib/os-release
    fi
fi

if [[ -f /usr/share/pixmaps/otelax-watermark.png ]]; then
    if [[ -d /usr/share/plymouth/themes/spinner ]]; then
        cp -f /usr/share/pixmaps/otelax-watermark.png /usr/share/plymouth/themes/spinner/watermark.png
    fi
    cp -f /usr/share/pixmaps/otelax-watermark.png /usr/share/pixmaps/system-logo-white.png

    KERNEL_PATH="$(find /usr/lib/modules -maxdepth 2 -type f -name 'vmlinuz' | head -n 1 || true)"
    if [[ -n "${KERNEL_PATH}" ]] && command -v dracut >/dev/null 2>&1; then
        KVER="$(basename "$(dirname "${KERNEL_PATH}")")"
        echo "==> [03-services] Rebuilding initramfs with Otelax OS Plymouth watermark (${KVER})"
        dracut --no-hostonly --kver "${KVER}" --reproducible --zstd -f "/usr/lib/modules/${KVER}/initramfs.img"
    fi
fi

echo "==> [03-services] System services configuration completed"

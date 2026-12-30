#!/usr/bin/env bash
set -euo pipefail

HYPRLAND_VERSION="${HYPRLAND_VERSION:-0.57.2}"
AKMODS_DIR="/tmp/akmods-rpms"

DNF_CMD="dnf5"
if ! command -v dnf5 >/dev/null 2>&1; then
    DNF_CMD="dnf"
fi

echo "==> [02-packages] Installing NVIDIA Open kmods and userspace stack"

if [[ ! -d "${AKMODS_DIR}" ]]; then
    echo "ERROR: ${AKMODS_DIR} not found. Prebuilt NVIDIA akmods must be staged before 02-packages.sh." >&2
    exit 1
fi

mapfile -t NVIDIA_KMOD_RPMS < <(find "${AKMODS_DIR}" -type f -name 'kmod-nvidia-*.rpm' | sort)
if [[ ${#NVIDIA_KMOD_RPMS[@]} -eq 0 ]]; then
    echo "ERROR: No kmod-nvidia-*.rpm files found under ${AKMODS_DIR}." >&2
    exit 1
fi

mapfile -t NVIDIA_ADDON_RPMS < <(find "${AKMODS_DIR}" -type f -name 'ublue-os-nvidia-addons*.rpm' | sort)
if [[ ${#NVIDIA_ADDON_RPMS[@]} -gt 0 ]]; then
    "${DNF_CMD}" install -y "${NVIDIA_ADDON_RPMS[@]}"
fi

mapfile -t NVIDIA_USERSPACE_RPMS < <(
    find "${AKMODS_DIR}/nvidia" -type f \( \
        -name 'nvidia-driver-*.rpm' -o \
        -name 'nvidia-kmod-common-*.rpm' -o \
        -name 'nvidia-modprobe-*.rpm' -o \
        -name 'nvidia-persistenced-*.rpm' -o \
        -name 'nvidia-settings-*.rpm' -o \
        -name 'nvidia-libXNVCtrl-*.rpm' -o \
        -name 'libnvidia-fbc-*.rpm' -o \
        -name 'xorg-x11-nvidia-*.rpm' \
    \) | sort
)
if [[ ${#NVIDIA_USERSPACE_RPMS[@]} -eq 0 ]]; then
    echo "ERROR: No NVIDIA userspace RPMs found under ${AKMODS_DIR}/nvidia." >&2
    exit 1
fi

echo "==> [02-packages] Installing NVIDIA RPMs from ${AKMODS_DIR}:"
printf '    %s\n' "${NVIDIA_KMOD_RPMS[@]}" "${NVIDIA_USERSPACE_RPMS[@]}"

"${DNF_CMD}" install -y \
    "${NVIDIA_KMOD_RPMS[@]}" \
    "${NVIDIA_USERSPACE_RPMS[@]}" \
    libva-nvidia-driver

# Remove staged akmods RPMs immediately after installation
rm -rf "${AKMODS_DIR}"

echo "==> [02-packages] Installing Intel Mesa (x86_64 and i686) and Vulkan drivers"
"${DNF_CMD}" install -y \
    mesa-dri-drivers \
    mesa-vulkan-drivers \
    intel-media-driver \
    mesa-dri-drivers.i686 \
    mesa-vulkan-drivers.i686 \
    vulkan-loader \
    pciutils

echo "==> [02-packages] Installing Wayland-only Hyprland desktop stack"
"${DNF_CMD}" install -y \
    hyprland \
    hyprpaper \
    hyprlock \
    hypridle \
    hyprpolkitagent \
    xdg-desktop-portal-hyprland \
    xdg-desktop-portal-gtk \
    qt5-qtwayland \
    qt6-qtwayland \
    waybar \
    fuzzel \
    mako \
    foot \
    grim \
    slurp \
    greetd \
    tuigreet \
    wl-clipboard \
    brightnessctl \
    pavucontrol \
    thunar \
    pipewire \
    pipewire-pulseaudio \
    wireplumber \
    NetworkManager \
    NetworkManager-wifi \
    wpa_supplicant \
    bluez \
    gtk4-layer-shell \
    pcmanfm-qt \
    layer-shell-qt \
    fontawesome-fonts-all \
    jetbrains-mono-fonts \
    papirus-icon-theme \
    xdg-user-dirs \
    firefox \
    unar \
    7zip \
    file-roller \
    thunar-archive-plugin \
    thunar-volman \
    gvfs \
    gvfs-mtp \
    gvfs-smb \
    loupe \
    libreoffice-writer \
    libreoffice-calc \
    libreoffice-impress \
    libreoffice-draw \
    libreoffice-langpack-es \
    bolt \
    gvfs-gphoto2 \
    gvfs-afc \
    cups-browsed \
    system-config-printer \
    steam-devices

echo "==> [02-packages] Verifying pinned Hyprland version (${HYPRLAND_VERSION})"
INSTALLED_HYPRLAND_VERSION="$(rpm -q --qf '%{VERSION}\n' hyprland)"
if [[ "${INSTALLED_HYPRLAND_VERSION}" != "${HYPRLAND_VERSION}" ]]; then
    echo "ERROR: Hyprland version mismatch! Expected '${HYPRLAND_VERSION}', installed '${INSTALLED_HYPRLAND_VERSION}'." >&2
    exit 1
fi
echo "==> [02-packages] Hyprland version verified: ${INSTALLED_HYPRLAND_VERSION}"

echo "==> [02-packages] Installing programming toolchains and VSCodium"
"${DNF_CMD}" install -y \
    podman \
    podman-compose \
    buildah \
    skopeo \
    codium \
    git \
    python3 \
    python3-pip \
    nodejs \
    npm \
    rust \
    cargo \
    golang \
    gcc \
    gcc-c++ \
    clang \
    make \
    cmake \
    pkgconf-pkg-config

echo "==> [02-packages] Installing gaming stack (Steam, MangoHud, GameMode)"
"${DNF_CMD}" install -y \
    steam \
    mangohud \
    gamemode

echo "==> [02-packages] Installing Android support (Waydroid)"
"${DNF_CMD}" install -y \
    waydroid

echo "==> [02-packages] Installing Electron and transport runtime dependencies for Antigravity Hub"
"${DNF_CMD}" install -y \
    gtk3 \
    nss \
    alsa-lib \
    libXScrnSaver \
    libnotify \
    libsecret \
    python3-google-crc32c

echo "==> [02-packages] Verifying absence of proprietary Antigravity Hub and Microsoft VS Code binaries"
if [[ -e /var/opt/antigravity ]] || [[ -x /usr/bin/code ]] || rpm -q code >/dev/null 2>&1; then
    echo "ERROR: Forbidden proprietary binary (Antigravity Hub or Microsoft VS Code) detected in image." >&2
    exit 1
fi

echo "==> [02-packages] Package installation completed"

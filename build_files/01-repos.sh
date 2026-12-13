#!/usr/bin/env bash
set -euo pipefail

FEDORA_VERSION="${FEDORA_VERSION:-45}"
# Primary Hyprland COPR for Fedora 45.
# Documented fallback COPR: lionheartp/Hyprland (override via HYPRLAND_COPR=lionheartp/Hyprland)
HYPRLAND_COPR="${HYPRLAND_COPR:-sdegler/hyprland}"

echo "==> [01-repos] Configuring repositories for Fedora ${FEDORA_VERSION}"

# 1. Configure Hyprland COPR repository (fedora-45-x86_64)
if [[ "${HYPRLAND_COPR}" != */* ]]; then
    echo "ERROR: HYPRLAND_COPR must be in 'owner/project' format (got: '${HYPRLAND_COPR}')" >&2
    exit 1
fi

COPR_OWNER="${HYPRLAND_COPR%%/*}"
COPR_PROJECT="${HYPRLAND_COPR##*/}"
COPR_REPO_URL="https://copr.fedorainfracloud.org/coprs/${COPR_OWNER}/${COPR_PROJECT}/repo/fedora-${FEDORA_VERSION}/${COPR_OWNER}-${COPR_PROJECT}-fedora-${FEDORA_VERSION}.repo"

echo "==> [01-repos] Enabling Hyprland COPR: ${HYPRLAND_COPR} (fedora-${FEDORA_VERSION})"
curl -fsSL "${COPR_REPO_URL}" -o /etc/yum.repos.d/otelax-hyprland.repo

# 2. Configure official VSCodium RPM repository (no Microsoft VS Code)
echo "==> [01-repos] Configuring official VSCodium RPM repository"
rpm --import "https://gitlab.com/paulcarroty/vscodium-deb-rpm-repo/-/raw/master/pub.gpg"

cat <<'EOF' > /etc/yum.repos.d/vscodium.repo
[gitlab.com_paulcarroty_vscodium_repo]
name=download.vscodium.com
baseurl=https://paulcarroty.gitlab.io/vscodium-deb-rpm-repo/rpms/
enabled=1
gpgcheck=1
repo_gpgcheck=1
gpgkey=https://gitlab.com/paulcarroty/vscodium-deb-rpm-repo/-/raw/master/pub.gpg
metadata_expire=1h
EOF

# 3. Ensure RPM Fusion (free and nonfree) repositories are installed and enabled
echo "==> [01-repos] Verifying RPM Fusion free and nonfree repositories"
DNF_CMD="dnf5"
if ! command -v dnf5 >/dev/null 2>&1; then
    DNF_CMD="dnf"
fi

if [[ ! -f /etc/yum.repos.d/rpmfusion-free.repo ]] || [[ ! -f /etc/yum.repos.d/rpmfusion-nonfree.repo ]]; then
    "${DNF_CMD}" install -y \
        "https://mirrors.rpmfusion.org/free/fedora/rpmfusion-free-release-${FEDORA_VERSION}.noarch.rpm" \
        "https://mirrors.rpmfusion.org/nonfree/fedora/rpmfusion-nonfree-release-${FEDORA_VERSION}.noarch.rpm"
fi

for repo_file in \
    /etc/yum.repos.d/rpmfusion-free.repo \
    /etc/yum.repos.d/rpmfusion-free-updates.repo \
    /etc/yum.repos.d/rpmfusion-nonfree.repo \
    /etc/yum.repos.d/rpmfusion-nonfree-updates.repo; do
    if [[ -f "${repo_file}" ]]; then
        sed -i '0,/enabled=0/s//enabled=1/' "${repo_file}"
    fi
done

echo "==> [01-repos] Repository configuration completed"

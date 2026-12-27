#!/usr/bin/env bash
set -euo pipefail

# Otelax OS QEMU Headless Smoke Test
# Usage: ./tests/qemu-smoke-test.sh <path-to-disk.qcow2> <path-to-ssh-private-key> [ssh-user]
# Default ssh-user is 'root' (ephemeral SSH key injected only in CI test qcow2 via bib-config.toml).
#
# Acceleration & Timeouts:
# - When /dev/kvm is available and accessible, QEMU runs with KVM acceleration (-enable-kvm -cpu host)
#   and a default boot timeout of 180s.
# - When /dev/kvm is unavailable (e.g. standard GitHub Actions ubuntu-latest runners), QEMU falls back
#   to software emulation (-accel tcg -cpu max) with a generous default boot timeout of 600s.
#   Override with BOOT_TIMEOUT=<seconds> if needed.

QCOW2_IMAGE="${1:-}"
SSH_KEY="${2:-}"
SSH_USER="${3:-root}"
SSH_PORT="${QEMU_SSH_PORT:-2222}"
QEMU_MEM="${QEMU_MEM:-4096}"
QEMU_CPUS="${QEMU_CPUS:-2}"

if [[ -z "${QCOW2_IMAGE}" ]] || [[ ! -f "${QCOW2_IMAGE}" ]]; then
    echo "ERROR: qcow2 image path is required and must exist." >&2
    echo "Usage: $0 <path-to-disk.qcow2> <path-to-ssh-private-key> [ssh-user]" >&2
    exit 1
fi

if [[ -z "${SSH_KEY}" ]] || [[ ! -f "${SSH_KEY}" ]]; then
    echo "ERROR: SSH private key path is required and must exist." >&2
    exit 1
fi

QEMU_BIN="${QEMU_BIN:-qemu-system-x86_64}"
if ! command -v "${QEMU_BIN}" >/dev/null 2>&1; then
    echo "ERROR: ${QEMU_BIN} not found in PATH." >&2
    exit 1
fi

# Detect KVM vs TCG software emulation
ACCEL_ARGS=()
if [[ -r /dev/kvm ]] && [[ -w /dev/kvm ]]; then
    echo "==> [qemu-smoke] /dev/kvm available: using hardware KVM acceleration"
    ACCEL_ARGS=(-enable-kvm -cpu host)
    BOOT_TIMEOUT="${BOOT_TIMEOUT:-180}"
else
    echo "==> [qemu-smoke] /dev/kvm unavailable: falling back to TCG software emulation (generous timeout)"
    ACCEL_ARGS=(-accel tcg -cpu max)
    BOOT_TIMEOUT="${BOOT_TIMEOUT:-600}"
fi

# Locate OVMF UEFI firmware (code readonly + writable per-run copy of VARS)
OVMF_CODE="${OVMF_CODE:-/usr/share/OVMF/OVMF_CODE_4M.fd}"
OVMF_VARS="${OVMF_VARS:-/usr/share/OVMF/OVMF_VARS_4M.fd}"

if [[ ! -f "${OVMF_CODE}" ]]; then
    echo "ERROR: UEFI firmware code file not found: ${OVMF_CODE}" >&2
    exit 1
fi
if [[ ! -f "${OVMF_VARS}" ]]; then
    echo "ERROR: UEFI firmware vars file not found: ${OVMF_VARS}" >&2
    exit 1
fi

WORK_DIR="$(mktemp -d)"
SERIAL_LOG="${WORK_DIR}/serial.log"
OVMF_VARS_COPY="${WORK_DIR}/OVMF_VARS_4M.fd"
cp "${OVMF_VARS}" "${OVMF_VARS_COPY}"
QEMU_PID=""

cleanup() {
    if [[ -n "${QEMU_PID}" ]] && kill -0 "${QEMU_PID}" 2>/dev/null; then
        kill "${QEMU_PID}" 2>/dev/null || true
        wait "${QEMU_PID}" 2>/dev/null || true
    fi
    rm -rf "${WORK_DIR}"
}
trap cleanup EXIT

echo "==> [qemu-smoke] Booting ${QCOW2_IMAGE} (timeout=${BOOT_TIMEOUT}s, ssh_port=${SSH_PORT})"
"${QEMU_BIN}" \
    -machine q35 \
    "${ACCEL_ARGS[@]}" \
    -drive "if=pflash,format=raw,readonly=on,file=${OVMF_CODE}" \
    -drive "if=pflash,format=raw,file=${OVMF_VARS_COPY}" \
    -m "${QEMU_MEM}" \
    -smp "${QEMU_CPUS}" \
    -display none \
    -serial "file:${SERIAL_LOG}" \
    -drive "file=${QCOW2_IMAGE},format=qcow2,if=virtio" \
    -netdev "user,id=net0,hostfwd=tcp:127.0.0.1:${SSH_PORT}-:22" \
    -device virtio-net-pci,netdev=net0 \
    -snapshot &
QEMU_PID=$!

SSH_OPTS=(
    -i "${SSH_KEY}"
    -p "${SSH_PORT}"
    -o StrictHostKeyChecking=no
    -o UserKnownHostsFile=/dev/null
    -o ConnectTimeout=5
    -o BatchMode=yes
)

run_ssh() {
    local remote_cmd="$1"
    # shellcheck disable=SC2029
    ssh "${SSH_OPTS[@]}" "${SSH_USER}@127.0.0.1" "${remote_cmd}"
}

run_ssh_script() {
    ssh "${SSH_OPTS[@]}" "${SSH_USER}@127.0.0.1" "bash -euo pipefail -s"
}

# 1. Wait for VM boot & SSH readiness
ELAPSED=0
while ! run_ssh "true" >/dev/null 2>&1; do
    if ! kill -0 "${QEMU_PID}" 2>/dev/null; then
        echo "ERROR: QEMU exited unexpectedly before SSH became ready." >&2
        tail -n 50 "${SERIAL_LOG}" >&2 || true
        exit 1
    fi
    if [[ "${ELAPSED}" -ge "${BOOT_TIMEOUT}" ]]; then
        echo "ERROR: Timed out after ${BOOT_TIMEOUT}s waiting for VM SSH." >&2
        tail -n 50 "${SERIAL_LOG}" >&2 || true
        exit 1
    fi
    sleep 5
    ELAPSED=$((ELAPSED + 5))
done
echo "==> [qemu-smoke] PASS: System booted and SSH is reachable (${ELAPSED}s)"

# 2. Verify kernel cmdline contains nvidia-drm.modeset=1
echo "==> [qemu-smoke] Checking /proc/cmdline for nvidia-drm.modeset=1"
CMDLINE="$(run_ssh "cat /proc/cmdline")"
echo "    /proc/cmdline: ${CMDLINE}"
if ! grep -q 'nvidia-drm.modeset=1' <<< "${CMDLINE}"; then
    echo "ERROR: nvidia-drm.modeset=1 missing from /proc/cmdline" >&2
    exit 1
fi
echo "==> [qemu-smoke] PASS: nvidia-drm.modeset=1 present in /proc/cmdline"

# 3. Verify otelax-firstboot --dry-run runs without errors
echo "==> [qemu-smoke] Running otelax-firstboot --dry-run"
if [[ "${SSH_USER}" == "root" ]]; then
    run_ssh "/usr/bin/otelax-firstboot --dry-run"
else
    run_ssh "sudo -n /usr/bin/otelax-firstboot --dry-run"
fi
echo "==> [qemu-smoke] PASS: otelax-firstboot --dry-run succeeded"

# 4. Verify Hyprland package version and configuration syntax (without starting compositor)
echo "==> [qemu-smoke] Verifying Hyprland version and config"
run_ssh_script <<'REMOTE_EOF'
EXPECTED_HYPRLAND_VERSION="0.57.2"
ACTUAL_HYPRLAND_VERSION="$(rpm -q --qf '%{VERSION}\n' hyprland)"
echo "    rpm hyprland version: ${ACTUAL_HYPRLAND_VERSION}"
if [[ "${ACTUAL_HYPRLAND_VERSION}" != "${EXPECTED_HYPRLAND_VERSION}" ]]; then
    echo "ERROR: Expected hyprland version ${EXPECTED_HYPRLAND_VERSION}, got ${ACTUAL_HYPRLAND_VERSION}" >&2
    exit 1
fi

Hyprland --version

# In Hyprland v0.57.2 (src/main.cpp), XDG_RUNTIME_DIR and isSudo() are checked
# before --verify-config runs, so drop privileges to nobody without --i-am-really-stupid.
mkdir -p /tmp/hypr-verify
chown nobody:nobody /tmp/hypr-verify
chmod 0700 /tmp/hypr-verify
if ! out="$(runuser -u nobody -- env HOME=/tmp XDG_RUNTIME_DIR=/tmp/hypr-verify \
    Hyprland --verify-config --config /etc/skel/.config/hypr/hyprland.lua 2>&1)"; then
    echo "ERROR: Hyprland --verify-config failed:" >&2
    echo "${out}" >&2
    rm -rf /tmp/hypr-verify
    exit 1
fi
echo "${out}"
rm -rf /tmp/hypr-verify
REMOTE_EOF
echo "==> [qemu-smoke] PASS: Hyprland version (${HYPRLAND_VERSION:-0.57.2}) and config verified"

# 5. Verify Electron sandbox readiness for Antigravity Hub
echo "==> [qemu-smoke] Checking Electron sandbox readiness (user namespaces / chrome-sandbox)"
run_ssh_script <<'REMOTE_EOF'
max_userns=$(cat /proc/sys/user/max_user_namespaces 2>/dev/null || echo 0)
if [[ "${max_userns}" -le 0 ]]; then
    echo "ERROR: user.max_user_namespaces is ${max_userns} (Electron sandbox requires > 0)" >&2
    exit 1
fi
if [[ -r /proc/sys/kernel/unprivileged_userns_clone ]]; then
    clone_val=$(cat /proc/sys/kernel/unprivileged_userns_clone)
    if [[ "${clone_val}" != "1" ]]; then
        echo "ERROR: kernel.unprivileged_userns_clone=${clone_val}" >&2
        exit 1
    fi
fi

# Verify Antigravity Hub symlink exists in /usr/bin
if [[ "$(readlink /usr/bin/antigravity-hub || true)" != "/var/opt/antigravity/antigravity-hub" ]]; then
    echo "ERROR: /usr/bin/antigravity-hub symlink missing or wrong" >&2
    exit 1
fi

# If Antigravity Hub was already installed, verify chrome-sandbox permissions and binary launch without sandbox error
if [[ -x /var/opt/antigravity/antigravity-hub ]]; then
    sandbox_bin=$(find /var/opt/antigravity -maxdepth 3 -name chrome-sandbox -type f | head -n 1 || true)
    if [[ -n "${sandbox_bin}" ]]; then
        mode=$(stat -c "%a" "${sandbox_bin}")
        owner=$(stat -c "%u" "${sandbox_bin}")
        if [[ "${owner}" != "0" || "${mode}" != "4755" ]]; then
            echo "INFO: chrome-sandbox is ${owner}:${mode}; relying on verified unprivileged user namespaces (${max_userns})"
        fi
    fi
    out=$(timeout 15s /usr/bin/antigravity-hub --version 2>&1 || true)
    if grep -qiE "SUID sandbox|sandbox.*not configured|setuid.*sandbox" <<< "${out}"; then
        echo "ERROR: Antigravity Hub reported Electron sandbox error: ${out}" >&2
        exit 1
    fi
fi
REMOTE_EOF
echo "==> [qemu-smoke] PASS: Electron sandbox readiness verified"

# 6. Verify greetd login manager readiness
echo "==> [qemu-smoke] Verifying greetd login manager readiness"
run_ssh_script <<'REMOTE_EOF'
GREETD_USER="$(awk -F'"' '/^[[:space:]]*user[[:space:]]*=/{print $2; exit}' /etc/greetd/config.toml)"
if [[ -z "${GREETD_USER}" ]]; then
    echo "ERROR: Could not parse user from /etc/greetd/config.toml" >&2
    exit 1
fi
if ! id "${GREETD_USER}" >/dev/null 2>&1; then
    echo "ERROR: Configured greetd user '${GREETD_USER}' does not exist" >&2
    exit 1
fi
echo "    greetd user verified: ${GREETD_USER}"

for bin in tuigreet start-hyprland; do
    if ! command -v "${bin}" >/dev/null 2>&1; then
        echo "ERROR: Required binary not found: ${bin}" >&2
        exit 1
    fi
done

if [[ ! -d /var/cache/tuigreet ]]; then
    echo "ERROR: /var/cache/tuigreet directory is missing" >&2
    exit 1
fi
CACHE_OWNER="$(stat -c '%U' /var/cache/tuigreet)"
if [[ "${CACHE_OWNER}" != "${GREETD_USER}" ]]; then
    echo "ERROR: /var/cache/tuigreet owner is '${CACHE_OWNER}', expected '${GREETD_USER}'" >&2
    exit 1
fi

if ! systemctl is-active --quiet greetd.service; then
    echo "ERROR: greetd.service is not active" >&2
    systemctl status greetd.service --no-pager >&2 || true
    journalctl -u greetd.service -b --no-pager | tail -n 30 >&2 || true
    exit 1
fi
echo "    greetd.service is active"
REMOTE_EOF
echo "==> [qemu-smoke] PASS: greetd login manager readiness verified"

echo "==> [qemu-smoke] ALL SMOKE TESTS PASSED"

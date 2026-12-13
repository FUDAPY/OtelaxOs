#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FIRSTBOOT_BIN="${REPO_ROOT}/system_files/usr/bin/otelax-firstboot"
UPDATER_BIN="${REPO_ROOT}/system_files/usr/bin/otelax-update-antigravity"

PASS_COUNT=0
FAIL_COUNT=0

pass() {
    echo "PASS: $1"
    PASS_COUNT=$((PASS_COUNT + 1))
}

fail() {
    echo "FAIL: $1" >&2
    FAIL_COUNT=$((FAIL_COUNT + 1))
}

setup_sandbox() {
    SANDBOX="$(mktemp -d)"
    MOCK_BIN="${SANDBOX}/mock_bin"
    MOCK_CALLS="${SANDBOX}/calls.log"
    mkdir -p "${MOCK_BIN}" "${SANDBOX}/var/log" "${SANDBOX}/var/lib/otelax" "${SANDBOX}/dev/binderfs" "${SANDBOX}/etc/profile.d"
    : > "${MOCK_CALLS}"

    # Build a valid tiny mock Antigravity Hub tarball with a non-obvious root directory name
    local stage="${SANDBOX}/tar_stage/AntigravityHub-linux-x64"
    mkdir -p "${stage}"
    cat <<'EOF' > "${stage}/antigravity-hub"
#!/usr/bin/env bash
echo "Antigravity Hub mock binary"
EOF
    chmod +x "${stage}/antigravity-hub"
    tar -czf "${SANDBOX}/valid-hub.tar.gz" -C "${SANDBOX}/tar_stage" "AntigravityHub-linux-x64"

    # Build a corrupt tarball
    printf 'not-a-valid-gzip-tarball' > "${SANDBOX}/corrupt-hub.tar.gz"

    # Create mock commands
    cat <<'EOF' > "${MOCK_BIN}/lspci"
#!/usr/bin/env bash
printf '%s\n' "${MOCK_LSPCI_OUTPUT:-00:02.0 VGA compatible controller: Intel Corporation UHD Graphics}"
EOF

    cat <<'EOF' > "${MOCK_BIN}/mountpoint"
#!/usr/bin/env bash
exit 1
EOF

    cat <<'EOF' > "${MOCK_BIN}/mount"
#!/usr/bin/env bash
echo "mount $*" >> "${MOCK_CALLS}"
exit 0
EOF

    cat <<'EOF' > "${MOCK_BIN}/systemctl"
#!/usr/bin/env bash
echo "systemctl $*" >> "${MOCK_CALLS}"
exit 0
EOF

    cat <<'EOF' > "${MOCK_BIN}/flatpak"
#!/usr/bin/env bash
echo "flatpak $*" >> "${MOCK_CALLS}"
if [[ "${MOCK_FLATPAK_FAIL:-0}" == "1" ]]; then
    exit 1
fi
exit 0
EOF

    cat <<'EOF' > "${MOCK_BIN}/modprobe"
#!/usr/bin/env bash
echo "modprobe $*" >> "${MOCK_CALLS}"
exit 0
EOF

    # Guard: rpm-ostree must NEVER be called
    cat <<'EOF' > "${MOCK_BIN}/rpm-ostree"
#!/usr/bin/env bash
echo "FORBIDDEN: rpm-ostree $*" >> "${MOCK_CALLS}"
exit 99
EOF

    cat <<'EOF' > "${MOCK_BIN}/curl"
#!/usr/bin/env bash
set -euo pipefail
echo "curl $*" >> "${MOCK_CALLS}"

if [[ "${MOCK_CURL_FAIL:-0}" == "1" ]]; then
    exit 22
fi

VERSION="${MOCK_HUB_VERSION:-9.9.9-test}"
TAR_SRC="${SANDBOX}/valid-hub.tar.gz"
if [[ "${MOCK_TAR_CORRUPT:-0}" == "1" ]]; then
    TAR_SRC="${SANDBOX}/corrupt-hub.tar.gz"
fi

OUT_FILE=""
HEADER_FILE=""
URL=""
IS_HEAD=0

while [[ $# -gt 0 ]]; do
    case "$1" in
        -o|--output)
            OUT_FILE="$2"
            shift 2
            ;;
        -D|--dump-header)
            HEADER_FILE="$2"
            shift 2
            ;;
        -I|--head)
            IS_HEAD=1
            shift
            ;;
        http://*|https://*)
            URL="$1"
            shift
            ;;
        *)
            shift
            ;;
    esac
done

if [[ "${URL}" == *"antigravity.google/download/linux"* ]]; then
    HTML="<html><body><a href=\"https://storage.googleapis.com/antigravity-public/antigravity-hub/${VERSION}/linux-x64/Antigravity.tar.gz\">Hub</a></body></html>"
    if [[ -n "${OUT_FILE}" ]]; then
        printf '%s\n' "${HTML}" > "${OUT_FILE}"
    else
        printf '%s\n' "${HTML}"
    fi
    exit 0
fi

SIZE="$(stat -c%s "${TAR_SRC}")"
HEADERS="$(printf 'HTTP/2 200\r\ncontent-length: %s\r\nx-goog-hash: crc32c=AAAAAA==\r\n\r\n' "${SIZE}")"

if [[ -n "${HEADER_FILE}" ]]; then
    printf '%s' "${HEADERS}" > "${HEADER_FILE}"
fi

if [[ "${IS_HEAD}" == "1" ]]; then
    printf '%s' "${HEADERS}"
    exit 0
fi

if [[ -n "${OUT_FILE}" ]]; then
    cp "${TAR_SRC}" "${OUT_FILE}"
else
    cat "${TAR_SRC}"
fi
EOF

    chmod +x "${MOCK_BIN}"/*

    printf 'BOOT_IMAGE=/vmlinuz quiet\n' > "${SANDBOX}/cmdline_no_modeset"
    printf 'BOOT_IMAGE=/vmlinuz quiet nvidia-drm.modeset=1\n' > "${SANDBOX}/cmdline_with_modeset"
    printf 'nodev\tsysfs\nnodev\tbinder\n' > "${SANDBOX}/filesystems_with_binder"
}

cleanup_sandbox() {
    rm -rf "${SANDBOX}"
}

run_firstboot() {
    env \
        PATH="${MOCK_BIN}:${PATH}" \
        SANDBOX="${SANDBOX}" \
        MOCK_CALLS="${MOCK_CALLS}" \
        OTELAX_LOG_FILE="${SANDBOX}/var/log/otelax-firstboot.log" \
        OTELAX_STATE_DIR="${SANDBOX}/var/lib/otelax" \
        OTELAX_ANTIGRAVITY_DIR="${SANDBOX}/var/opt/antigravity" \
        OTELAX_BINDERFS_DIR="${SANDBOX}/dev/binderfs" \
        OTELAX_PROFILE_DIR="${SANDBOX}/etc/profile.d" \
        OTELAX_PROC_FILESYSTEMS="${SANDBOX}/filesystems_with_binder" \
        OTELAX_SKIP_CRC32C_VERIFY="${OTELAX_SKIP_CRC32C_VERIFY:-1}" \
        "${FIRSTBOOT_BIN}" "$@"
}

run_updater() {
    env \
        PATH="${MOCK_BIN}:${PATH}" \
        SANDBOX="${SANDBOX}" \
        MOCK_CALLS="${MOCK_CALLS}" \
        OTELAX_LOG_FILE="${SANDBOX}/var/log/otelax-firstboot.log" \
        OTELAX_ANTIGRAVITY_DIR="${SANDBOX}/var/opt/antigravity" \
        OTELAX_SKIP_CRC32C_VERIFY="${OTELAX_SKIP_CRC32C_VERIFY:-1}" \
        "${UPDATER_BIN}"
}

echo "==> Running Otelax OS first-boot unit tests"

# Check binaries exist first
if [[ ! -x "${FIRSTBOOT_BIN}" ]] || [[ ! -x "${UPDATER_BIN}" ]]; then
    fail "Required executables missing: ${FIRSTBOOT_BIN} and/or ${UPDATER_BIN}"
    echo "Summary: ${PASS_COUNT} passed, ${FAIL_COUNT} failed"
    exit 1
fi

# Test 1: Intel-only setup, logging, binderfs, Flatpak, Antigravity Hub install
setup_sandbox
if MOCK_LSPCI_OUTPUT="00:02.0 VGA compatible controller: Intel Corporation UHD Graphics 630" \
   OTELAX_PROC_CMDLINE="${SANDBOX}/cmdline_no_modeset" \
   run_firstboot >/dev/null 2>&1; then
    if grep -q "GPU detected: intel" "${SANDBOX}/var/log/otelax-firstboot.log" && \
       grep -q "mount -t binder binder" "${MOCK_CALLS}" && \
       grep -q "systemctl enable --now waydroid-container.service" "${MOCK_CALLS}" && \
       grep -q "net.davidotek.pupgui2" "${MOCK_CALLS}" && \
       [[ -x "${SANDBOX}/var/opt/antigravity/antigravity-hub" ]] && \
       grep -q "9.9.9-test" "${SANDBOX}/var/log/otelax-firstboot.log" && \
       grep -qi "sha-256" "${SANDBOX}/var/log/otelax-firstboot.log" && \
       [[ -f "${SANDBOX}/var/lib/otelax/firstboot.done" ]] && \
       ! grep -q "FORBIDDEN: rpm-ostree" "${MOCK_CALLS}"; then
        pass "Intel-only full flow, binderfs, Flatpak, Antigravity Hub & logging"
    else
        fail "Intel-only flow missed expected side effects or log entries"
    fi
else
    fail "Intel-only execution exited non-zero"
fi
cleanup_sandbox

# Test 2: Hybrid Intel + NVIDIA warns if nvidia-drm.modeset=1 missing
setup_sandbox
HYBRID_LSPCI=$'00:02.0 VGA compatible controller: Intel Corporation UHD Graphics\n01:00.0 3D controller: NVIDIA Corporation TU117M [GeForce GTX 1650 Mobile]'
if MOCK_LSPCI_OUTPUT="${HYBRID_LSPCI}" \
   OTELAX_PROC_CMDLINE="${SANDBOX}/cmdline_no_modeset" \
   run_firstboot >/dev/null 2>&1; then
    if grep -q "GPU detected: hybrid" "${SANDBOX}/var/log/otelax-firstboot.log" && \
       grep -q "WARNING.*nvidia-drm.modeset=1" "${SANDBOX}/var/log/otelax-firstboot.log"; then
        pass "Hybrid Intel+NVIDIA detection and missing modeset=1 warning"
    else
        fail "Hybrid Intel+NVIDIA missing expected mode or warning in log"
    fi
else
    fail "Hybrid Intel+NVIDIA execution exited non-zero"
fi
cleanup_sandbox

# Test 3: --dry-run executes no real side effects
setup_sandbox
if MOCK_LSPCI_OUTPUT="${HYBRID_LSPCI}" \
   OTELAX_PROC_CMDLINE="${SANDBOX}/cmdline_with_modeset" \
   run_firstboot --dry-run >/dev/null 2>&1; then
    if ! grep -q "^mount " "${MOCK_CALLS}" && \
       ! grep -q "^flatpak " "${MOCK_CALLS}" && \
       ! grep -q "^systemctl " "${MOCK_CALLS}" && \
       [[ ! -e "${SANDBOX}/var/opt/antigravity" ]] && \
       [[ ! -f "${SANDBOX}/var/lib/otelax/firstboot.done" ]] && \
       grep -q "DRY-RUN" "${SANDBOX}/var/log/otelax-firstboot.log"; then
        pass "--dry-run performs no real system modifications"
    else
        fail "--dry-run performed unexpected side effects"
    fi
else
    fail "--dry-run exited non-zero"
fi
cleanup_sandbox

# Test 4: Idempotency (already installed version is not reinstalled)
setup_sandbox
OTELAX_PROC_CMDLINE="${SANDBOX}/cmdline_with_modeset" run_firstboot >/dev/null 2>&1 || true
: > "${MOCK_CALLS}"
if OTELAX_PROC_CMDLINE="${SANDBOX}/cmdline_with_modeset" run_firstboot >/dev/null 2>&1; then
    if grep -q "already installed" "${SANDBOX}/var/log/otelax-firstboot.log"; then
        pass "Idempotency skips reinstalling current Antigravity Hub version"
    else
        fail "Idempotency did not report already-installed Antigravity Hub"
    fi
else
    fail "Second run (idempotency) exited non-zero"
fi
cleanup_sandbox

# Test 5: Download failure exits non-zero and logs error
setup_sandbox
if MOCK_CURL_FAIL=1 OTELAX_PROC_CMDLINE="${SANDBOX}/cmdline_with_modeset" run_firstboot >/dev/null 2>&1; then
    fail "Download failure should have exited non-zero"
else
    if grep -q "ERROR" "${SANDBOX}/var/log/otelax-firstboot.log"; then
        pass "Download failure aborts cleanly and logs error"
    else
        fail "Download failure did not log ERROR"
    fi
fi
cleanup_sandbox

# Test 6: Corrupt tarball fails tar -tzf check and does not install
setup_sandbox
if MOCK_TAR_CORRUPT=1 OTELAX_PROC_CMDLINE="${SANDBOX}/cmdline_with_modeset" run_firstboot >/dev/null 2>&1; then
    fail "Corrupt tarball should have exited non-zero"
else
    if [[ ! -x "${SANDBOX}/var/opt/antigravity/antigravity-hub" ]] && \
       grep -q "tar" "${SANDBOX}/var/log/otelax-firstboot.log"; then
        pass "Corrupt tarball fails tar -tzf check without installing"
    else
        fail "Corrupt tarball handling did not behave as expected"
    fi
fi
cleanup_sandbox

# Test 7: Absence of rpm-ostree in both scripts
if ! grep -Eq '^[[:space:]]*[^#]*\brpm-ostree\b' "${FIRSTBOOT_BIN}" "${UPDATER_BIN}"; then
    pass "Neither otelax-firstboot nor otelax-update-antigravity invokes rpm-ostree"
else
    fail "Found rpm-ostree invocation in firstboot/updater scripts"
fi

# Test 8: otelax-update-antigravity atomic update and rollback on failure
setup_sandbox
if MOCK_HUB_VERSION="9.9.9-test" run_updater >/dev/null 2>&1 && \
   MOCK_HUB_VERSION="9.10.0-test" run_updater >/dev/null 2>&1 && \
   [[ "$(cat "${SANDBOX}/var/opt/antigravity/.version")" == "9.10.0-test" ]]; then
    if MOCK_HUB_VERSION="9.11.0-bad" MOCK_TAR_CORRUPT=1 run_updater >/dev/null 2>&1; then
        fail "Updater should fail on corrupt tarball"
    elif [[ "$(cat "${SANDBOX}/var/opt/antigravity/.version")" == "9.10.0-test" ]] && \
         [[ -x "${SANDBOX}/var/opt/antigravity/antigravity-hub" ]]; then
        pass "otelax-update-antigravity atomic update and rollback preservation"
    else
        fail "Updater failed to preserve previous installation on corrupt update"
    fi
else
    fail "otelax-update-antigravity failed initial/upgrade steps"
fi
cleanup_sandbox

# Test 9: Flatpak failure logs WARNING and does not prevent Antigravity Hub installation
setup_sandbox
if MOCK_FLATPAK_FAIL=1 OTELAX_PROC_CMDLINE="${SANDBOX}/cmdline_with_modeset" run_firstboot >/dev/null 2>&1; then
    if grep -q "WARNING: ProtonUp-Qt Flatpak installation failed" "${SANDBOX}/var/log/otelax-firstboot.log" && \
       [[ -x "${SANDBOX}/var/opt/antigravity/antigravity-hub" ]] && \
       [[ -f "${SANDBOX}/var/lib/otelax/firstboot.done" ]]; then
        pass "Flatpak failure logs WARNING and still installs Antigravity Hub"
    else
        fail "Flatpak failure did not log WARNING or failed to install Antigravity Hub"
    fi
else
    fail "Flatpak failure should not abort firstboot when required steps pass"
fi
cleanup_sandbox

echo "Summary: ${PASS_COUNT} passed, ${FAIL_COUNT} failed"
[[ "${FAIL_COUNT}" -eq 0 ]]

#!/usr/bin/env bash
set -euo pipefail

# Unit tests for system_files/usr/bin/gpu-run using mocked lspci and prime-run.
# Runs fully offline without real GPU hardware.

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
GPU_RUN="${REPO_ROOT}/system_files/usr/bin/gpu-run"

PASS_COUNT=0
FAIL_COUNT=0

TMP_DIR="$(mktemp -d)"
cleanup() {
    rm -rf "${TMP_DIR}"
}
trap cleanup EXIT

MOCK_BIN="${TMP_DIR}/bin"
mkdir -p "${MOCK_BIN}"

# Mock prime-run that records invocation and executes the command preserving exit code
cat > "${MOCK_BIN}/prime-run" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
echo "PRIME_RUN_CALLED=1" > "${MOCK_STATE_DIR}/prime_run_called"
printf '%s\n' "$*" > "${MOCK_STATE_DIR}/prime_run_args"
exec env __NV_PRIME_RENDER_OFFLOAD=1 __VK_LAYER_NV_optimus=NVIDIA_only __GLX_VENDOR_LIBRARY_NAME=nvidia "$@"
EOF
chmod 0755 "${MOCK_BIN}/prime-run"

# Helper to create a mocked lspci script with given stdout
set_mock_lspci() {
    local output="$1"
    cat > "${MOCK_BIN}/lspci" <<EOF
#!/usr/bin/env bash
cat <<'LSPCI_OUT'
${output}
LSPCI_OUT
EOF
    chmod 0755 "${MOCK_BIN}/lspci"
}

assert_contains() {
    local haystack="$1"
    local needle="$2"
    local label="$3"
    if grep -Fq "${needle}" <<< "${haystack}"; then
        return 0
    fi
    echo "FAIL [${label}]: expected output to contain '${needle}'" >&2
    echo "  Actual output:" >&2
    echo "${haystack}" >&2
    return 1
}

run_test() {
    local name="$1"
    shift
    MOCK_STATE_DIR="${TMP_DIR}/state_${name}"
    mkdir -p "${MOCK_STATE_DIR}"
    export MOCK_STATE_DIR
    export LSPCI_BIN="${MOCK_BIN}/lspci"
    export PRIME_RUN_BIN="${MOCK_BIN}/prime-run"

    if ( set -euo pipefail; "$@" ); then
        echo "PASS: ${name}"
        PASS_COUNT=$((PASS_COUNT + 1))
    else
        echo "FAIL: ${name}" >&2
        FAIL_COUNT=$((FAIL_COUNT + 1))
    fi
}

# 1. Intel only
test_intel_only() {
    set_mock_lspci "00:02.0 VGA compatible controller [0300]: Intel Corporation UHD Graphics 630 [8086:3e9b] (rev 02)"

    local info
    info="$("${GPU_RUN}")"
    assert_contains "${info}" "intel" "intel_only info mode"
    assert_contains "${info}" "none" "intel_only info var"

    local out
    out="$("${GPU_RUN}" env)"
    if grep -q '^DRI_PRIME=' <<< "${out}"; then
        echo "FAIL [intel_only]: DRI_PRIME should not be set for single Intel GPU" >&2
        return 1
    fi
    if [[ -f "${MOCK_STATE_DIR}/prime_run_called" ]]; then
        echo "FAIL [intel_only]: prime-run should not be called for Intel only" >&2
        return 1
    fi
}

# 2. AMD only
test_amd_only() {
    set_mock_lspci "03:00.0 VGA compatible controller [0300]: Advanced Micro Devices, Inc. [AMD/ATI] Navi 32 [1002:747e] (rev c8)"

    local info
    info="$("${GPU_RUN}")"
    assert_contains "${info}" "amd" "amd_only info mode"
    assert_contains "${info}" "none" "amd_only info var"

    local out
    out="$("${GPU_RUN}" env)"
    if grep -q '^DRI_PRIME=' <<< "${out}"; then
        echo "FAIL [amd_only]: DRI_PRIME should not be set for single AMD GPU" >&2
        return 1
    fi
    if [[ -f "${MOCK_STATE_DIR}/prime_run_called" ]]; then
        echo "FAIL [amd_only]: prime-run should not be called for AMD only" >&2
        return 1
    fi
}

# 3. AMD + Intel hybrid
test_amd_intel_hybrid() {
    set_mock_lspci "00:02.0 VGA compatible controller [0300]: Intel Corporation Alder Lake-P [8086:46a6] (rev 0c)
01:00.0 Display controller [0380]: Advanced Micro Devices, Inc. [AMD/ATI] Navi 24 [1002:743f] (rev c1)"

    local info
    info="$("${GPU_RUN}")"
    assert_contains "${info}" "hybrid-amd-intel" "amd_intel info mode"
    assert_contains "${info}" "DRI_PRIME=1002:743f!" "amd_intel info var"

    local out
    out="$("${GPU_RUN}" env)"
    assert_contains "${out}" "DRI_PRIME=1002:743f!" "amd_intel env DRI_PRIME"
    if [[ -f "${MOCK_STATE_DIR}/prime_run_called" ]]; then
        echo "FAIL [amd_intel]: prime-run should not be called for AMD+Intel" >&2
        return 1
    fi
}

# 4. AMD + NVIDIA hybrid
test_amd_nvidia_hybrid() {
    set_mock_lspci "05:00.0 VGA compatible controller [0300]: Advanced Micro Devices, Inc. [AMD/ATI] Cezanne [1002:1638] (rev c6)
01:00.0 3D controller [0302]: NVIDIA Corporation GA107M [GeForce RTX 3050 Mobile] [10de:25a2] (rev a1)"

    local info
    info="$("${GPU_RUN}")"
    assert_contains "${info}" "hybrid-amd-nvidia" "amd_nvidia info mode"
    assert_contains "${info}" "prime-run" "amd_nvidia info wrapper"

    local out
    out="$("${GPU_RUN}" env)"
    assert_contains "${out}" "__NV_PRIME_RENDER_OFFLOAD=1" "amd_nvidia offload env"
    if [[ ! -f "${MOCK_STATE_DIR}/prime_run_called" ]]; then
        echo "FAIL [amd_nvidia]: expected prime-run to be called" >&2
        return 1
    fi
}

# 5. Intel + NVIDIA hybrid
test_intel_nvidia_hybrid() {
    set_mock_lspci "00:02.0 VGA compatible controller [0300]: Intel Corporation CoffeeLake-H GT2 [UHD Graphics 630] [8086:3e9b]
01:00.0 3D controller [0302]: NVIDIA Corporation TU117M [GeForce GTX 1650 Mobile / Max-Q] [10de:1f91] (rev a1)"

    local info
    info="$("${GPU_RUN}")"
    assert_contains "${info}" "hybrid-intel-nvidia" "intel_nvidia info mode"
    assert_contains "${info}" "prime-run" "intel_nvidia info wrapper"

    local out
    out="$("${GPU_RUN}" env)"
    assert_contains "${out}" "__NV_PRIME_RENDER_OFFLOAD=1" "intel_nvidia offload env"
    if [[ ! -f "${MOCK_STATE_DIR}/prime_run_called" ]]; then
        echo "FAIL [intel_nvidia]: expected prime-run to be called" >&2
        return 1
    fi
}

# 6. No GPU detected
test_no_gpu() {
    set_mock_lspci "00:00.0 Host bridge [0600]: Red Hat, Inc. QEMU PCIe Host bridge [1b36:0008]"

    local info
    info="$("${GPU_RUN}")"
    assert_contains "${info}" "none" "no_gpu info mode"

    local out
    out="$("${GPU_RUN}" echo "hello-nogpu")"
    assert_contains "${out}" "hello-nogpu" "no_gpu command passthrough"
}

# 7. Exit code preservation across all paths
test_exit_code_preservation() {
    # Passthrough (Intel only)
    set_mock_lspci "00:02.0 VGA compatible controller [0300]: Intel Corporation UHD Graphics [8086:3e9b]"
    local rc=0
    "${GPU_RUN}" bash -c "exit 42" || rc=$?
    if [[ "${rc}" -ne 42 ]]; then
        echo "FAIL [exit_code passthrough]: expected 42, got ${rc}" >&2
        return 1
    fi

    # DRI_PRIME (AMD + Intel)
    set_mock_lspci "00:02.0 VGA compatible controller [0300]: Intel Corporation [8086:46a6]
01:00.0 Display controller [0380]: Advanced Micro Devices, Inc. [AMD/ATI] [1002:743f]"
    rc=0
    "${GPU_RUN}" bash -c "exit 37" || rc=$?
    if [[ "${rc}" -ne 37 ]]; then
        echo "FAIL [exit_code dri_prime]: expected 37, got ${rc}" >&2
        return 1
    fi

    # prime-run (Intel + NVIDIA)
    set_mock_lspci "00:02.0 VGA compatible controller [0300]: Intel Corporation [8086:3e9b]
01:00.0 3D controller [0302]: NVIDIA Corporation [10de:1f91]"
    rc=0
    "${GPU_RUN}" bash -c "exit 19" || rc=$?
    if [[ "${rc}" -ne 19 ]]; then
        echo "FAIL [exit_code prime_run]: expected 19, got ${rc}" >&2
        return 1
    fi
}

run_test "intel_only" test_intel_only
run_test "amd_only" test_amd_only
run_test "amd_intel_hybrid" test_amd_intel_hybrid
run_test "amd_nvidia_hybrid" test_amd_nvidia_hybrid
run_test "intel_nvidia_hybrid" test_intel_nvidia_hybrid
run_test "no_gpu" test_no_gpu
run_test "exit_code_preservation" test_exit_code_preservation

echo "==> gpu-run unit tests: ${PASS_COUNT} passed, ${FAIL_COUNT} failed"
[[ "${FAIL_COUNT}" -eq 0 ]]

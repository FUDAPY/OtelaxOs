#!/usr/bin/env bash
set -euo pipefail

# Otelax OS Netinstall ISO Builder
# Embeds kickstart/otelax.ks into the official Fedora 45 Everything netinst ISO using mkksiso.
# Usage: ./scripts/build-iso.sh [tag] [output-dir]

TAG="${1:-stable}"
OUTPUT_DIR="${2:-$(mktemp -d)}"
KS_FILE="${KS_FILE:-kickstart/otelax.ks}"
EXTRA_CMDLINE="${EXTRA_CMDLINE:-}"
BASE_ISO_CACHE="${BASE_ISO_CACHE:-}"

# Official Fedora 45 Everything netinst ISO & SHA-256 from:
# https://dl.fedoraproject.org/pub/fedora/linux/releases/45/Everything/x86_64/iso/Fedora-Everything-45-1.4-x86_64-CHECKSUM
BASE_ISO_URL="https://dl.fedoraproject.org/pub/fedora/linux/releases/45/Everything/x86_64/iso/Fedora-Everything-netinst-x86_64-45-1.4.iso"
BASE_ISO_SHA256="42abc36792f91575b2f541db19110cc661864819031e57cd5f5c9ec764ebbddf"

if [[ ! -f "${KS_FILE}" ]]; then
    echo "ERROR: Kickstart file not found: ${KS_FILE}" >&2
    exit 1
fi

if ! command -v mkksiso >/dev/null 2>&1; then
    echo "ERROR: mkksiso not found in PATH (install package 'lorax')." >&2
    exit 1
fi

if command -v ksvalidator >/dev/null 2>&1; then
    echo "==> Validating kickstart with ksvalidator (-v F45): ${KS_FILE}"
    ksvalidator -v F45 "${KS_FILE}"
else
    echo "WARNING: ksvalidator not available; skipping kickstart syntax validation."
fi

mkdir -p "${OUTPUT_DIR}"
WORK_DIR="$(mktemp -d)"
cleanup() {
    rm -rf "${WORK_DIR}"
}
trap cleanup EXIT

if [[ -n "${BASE_ISO_CACHE}" ]]; then
    mkdir -p "$(dirname "${BASE_ISO_CACHE}")"
    BASE_ISO_PATH="${BASE_ISO_CACHE}"
else
    BASE_ISO_PATH="${WORK_DIR}/Fedora-Everything-netinst-x86_64-45-1.4.iso"
fi
OUTPUT_ISO="${OUTPUT_DIR}/otelax-os-${TAG}-x86_64.iso"

if [[ ! -f "${BASE_ISO_PATH}" ]]; then
    echo "==> Downloading official Fedora 45 netinstall ISO"
    curl --fail --location --proto '=https' --tlsv1.2 \
        --retry 3 --retry-delay 5 \
        --output "${BASE_ISO_PATH}" \
        "${BASE_ISO_URL}"
else
    echo "==> Reusing cached base ISO: ${BASE_ISO_PATH}"
fi

echo "==> Verifying SHA-256 of base ISO"
ACTUAL_SHA256="$(sha256sum "${BASE_ISO_PATH}" | awk '{print $1}')"
if [[ "${ACTUAL_SHA256}" != "${BASE_ISO_SHA256}" ]]; then
    echo "ERROR: Base ISO SHA-256 mismatch!" >&2
    echo "  Expected: ${BASE_ISO_SHA256}" >&2
    echo "  Actual:   ${ACTUAL_SHA256}" >&2
    exit 1
fi
echo "==> Base ISO SHA-256 verified: ${ACTUAL_SHA256}"

MKKSISO_ARGS=(--ks "${KS_FILE}")
if [[ -n "${EXTRA_CMDLINE}" ]]; then
    MKKSISO_ARGS+=(-c "${EXTRA_CMDLINE}")
fi

echo "==> Building Otelax OS netinstall ISO: ${OUTPUT_ISO}"
mkksiso "${MKKSISO_ARGS[@]}" "${BASE_ISO_PATH}" "${OUTPUT_ISO}"

(
    cd "${OUTPUT_DIR}"
    sha256sum "$(basename "${OUTPUT_ISO}")" > "$(basename "${OUTPUT_ISO}").sha256"
)

echo "==> Built ISO successfully:"
ls -lh "${OUTPUT_ISO}" "${OUTPUT_ISO}.sha256"
cat "${OUTPUT_ISO}.sha256"

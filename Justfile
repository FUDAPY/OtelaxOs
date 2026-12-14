image_name := env_var_or_default("OTELAX_IMAGE", "ghcr.io/fudapy/otelaxos")
image_tag := env_var_or_default("OTELAX_TAG", "testing")
fedora_version := env_var_or_default("FEDORA_VERSION", "45")
hyprland_copr := env_var_or_default("HYPRLAND_COPR", "sdegler/hyprland")
hyprland_version := env_var_or_default("HYPRLAND_VERSION", "0.57.2")

default:
    @just --list

# Build the Otelax OS OCI image locally with podman
build:
    podman build \
        --pull=newer \
        --http-proxy=false \
        --build-arg FEDORA_VERSION={{fedora_version}} \
        --build-arg HYPRLAND_COPR={{hyprland_copr}} \
        --build-arg HYPRLAND_VERSION={{hyprland_version}} \
        -t {{image_name}}:{{image_tag}} \
        -f Containerfile .

# Lint shell scripts using local shellcheck or containerized shellcheck
lint-shell:
    #!/usr/bin/env bash
    set -euo pipefail
    mapfile -t scripts < <(find build_files tests system_files -type f \( -name "*.sh" -o -path "system_files/usr/bin/*" \) 2>/dev/null | sort)
    if [[ ${#scripts[@]} -eq 0 ]]; then
        echo "No shell scripts found to lint."
        exit 0
    fi
    if command -v shellcheck >/dev/null 2>&1; then
        shellcheck "${scripts[@]}"
    elif command -v podman >/dev/null 2>&1; then
        podman run --rm -v "${PWD}:/mnt:ro,Z" -w /mnt docker.io/koalaman/shellcheck:stable "${scripts[@]}"
    else
        echo "ERROR: neither shellcheck nor podman is available." >&2
        exit 1
    fi

# Run bootc container lint against the built image
lint-bootc:
    podman run --rm {{image_name}}:{{image_tag}} bootc container lint

# Run all linters
lint: lint-shell lint-bootc

# Run unit tests (available from Phase 5 onward)
test:
    #!/usr/bin/env bash
    set -euo pipefail
    if [[ -x tests/test-firstboot-unit.sh ]]; then
        ./tests/test-firstboot-unit.sh
    else
        echo "tests/test-firstboot-unit.sh not yet created (scheduled for Phase 5)."
    fi

ARG FEDORA_VERSION=45

FROM ghcr.io/ublue-os/akmods-nvidia-open:main-${FEDORA_VERSION} AS akmods-nvidia-open

FROM ghcr.io/ublue-os/base-main:${FEDORA_VERSION}

ARG FEDORA_VERSION=45
ARG HYPRLAND_COPR=sdegler/hyprland
ARG HYPRLAND_VERSION=0.57.2

LABEL org.opencontainers.image.title="Otelax OS" \
      org.opencontainers.image.description="Lightweight Wayland-only Hyprland desktop for developers and gamers based on Fedora Atomic" \
      org.opencontainers.image.source="https://github.com/FUDAPY/OtelaxOs" \
      org.opencontainers.image.vendor="Grupo Otelax Holding Paraguay - ZETTI DIGITAL PY"

# Stage precompiled NVIDIA Open kernel modules from ublue-os/akmods (installed and removed in 02-packages.sh)
COPY --from=akmods-nvidia-open /rpms /tmp/akmods-rpms

# Copy declarative system and desktop configuration files (including bootc kargs.d, greetd, skel, prime-run, protondb)
COPY system_files /
RUN chmod 0755 /usr/bin/prime-run /usr/bin/gpu-run /usr/bin/jajogua /usr/bin/otelax-panel /usr/bin/otelax-quick-settings /usr/bin/otelax-dock /usr/bin/otelax-desktop-clock /usr/bin/otelax-menu /usr/bin/otelax-voice /usr/bin/otelax-apply-appearance /usr/bin/otelax-firstboot /usr/bin/otelax-update-antigravity

# Symlink for Antigravity Hub (installed to /var/opt/antigravity on first boot; no proprietary binary in image)
RUN ln -sfn /var/opt/antigravity/antigravity-hub /usr/bin/antigravity-hub

# Copy build scripts into container (avoids SELinux user_home_t bind mount denial)
COPY build_files /ctx/build_files
RUN chmod 0755 /ctx/build_files/*.sh

# Phase 2: Configure repositories
RUN FEDORA_VERSION="${FEDORA_VERSION}" \
    HYPRLAND_COPR="${HYPRLAND_COPR}" \
    /ctx/build_files/01-repos.sh

# Phase 3: Install packages (including prebuilt NVIDIA kmods) and configure system services
RUN FEDORA_VERSION="${FEDORA_VERSION}" \
    HYPRLAND_VERSION="${HYPRLAND_VERSION}" \
    /ctx/build_files/02-packages.sh && \
    /ctx/build_files/03-services.sh

# Final cleanup and bootc container lint (always last)
RUN /ctx/build_files/04-cleanup.sh

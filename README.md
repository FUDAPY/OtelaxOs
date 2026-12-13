# Otelax OS

**Desarrollador:** Giuliano Catella - Grupo Otelax Holding Paraguay, División Tecnológica ZETTI DIGITAL PY — https://zetti.grupooh.online/  
**Repositorio:** `https://github.com/FUDAPY/OtelaxOs`  
**Imagen OCI:** `ghcr.io/fudapy/otelaxos` (`:testing` y `:stable`)

Otelax OS es una distribución de escritorio Linux inmutable, ligera y de bajo consumo de RAM orientada a programadores y gamers, construida sobre **Fedora Atomic 45 (`bootc` + `rpm-ostree`)** con **Hyprland** (sesión exclusivamente Wayland), soporte híbrido **Intel iGPU + NVIDIA dGPU** (`nvidia-open` precompilado mediante `ublue-os/akmods`) y soporte para contenedores Android con **Waydroid**.

---

## Características principales

- **Escritorio Wayland ligero:** `greetd` + `tuigreet` iniciando `Hyprland` (`0.57.2`), `waybar`, `fuzzel`, `mako`, `foot`, `grim`, `slurp`, `hyprpaper`, `hyprlock`, `hypridle`.
- **Programación:** `podman` (`podman.socket` habilitado), `buildah`, `skopeo`, **VSCodium (`codium`)** como editor del sistema, `git`, `python3`, `nodejs`, `rust`, `golang`, `gcc`, `clang`, `make`, `cmake`.
- **Gaming:** `steam`, `mangohud`, `gamemode`, `vulkan-loader`, drivers Mesa `x86_64` e `i686`, ProtonUp-Qt (instalado vía Flatpak en primer arranque) y acceso directo a ProtonDB.
- **GPU Híbrida (Intel + NVIDIA):** Módulos `kmod-nvidia-open` integrados en la imagen (sin compilación en primer arranque), `nvidia-drm.modeset=1` declarativo en `/usr/lib/bootc/kargs.d/10-nvidia.toml` y wrapper `prime-run`.
- **Android:** `waydroid` con configuración automática de `binderfs` en el primer arranque.
- **Orquestación multi-agente (Antigravity Hub):** Instalado en el primer arranque en `/var/opt/antigravity` y expuesto en `/usr/bin/antigravity-hub`.

> **Aviso de licencia sobre Google Antigravity Hub:** Antigravity Hub es software propietario (`LicenseRef-Google-Antigravity`). **No se redistribuye ni se incluye ningún binario propietario en la imagen OCI de Otelax OS.** El instalador de primer arranque lo descarga directamente desde la fuente oficial de Google (`https://antigravity.google/download/linux`) en el equipo del usuario.

---

## Instalación

### Desde un sistema Fedora Atomic / `bootc` existente

> **Nota sobre `:stable`:** La etiqueta `:stable` se publica automáticamente solo después de que la imagen `:testing` pase todas las pruebas unitarias y de arranque en QEMU en la rama `main`. Hasta que finalice el primer ciclo completo de CI en verde, utiliza `:testing`.

Para instalar la rama **estable** (recomendada):

```bash
sudo bootc switch ghcr.io/fudapy/otelaxos:stable
sudo systemctl reboot
```

Para instalar la rama **testing** (últimos cambios recién compilados):

```bash
sudo bootc switch ghcr.io/fudapy/otelaxos:testing
sudo systemctl reboot
```

### Generar una imagen de disco (`qcow2` / ISO)

Puedes generar un disco bootable con `bootc-image-builder`:

```bash
sudo podman pull ghcr.io/fudapy/otelaxos:stable
sudo podman run --rm -it --privileged --pull=newer \
  --security-opt label=type:unconfined_t \
  -v ./output:/output \
  -v /var/lib/containers/storage:/var/lib/containers/storage \
  quay.io/centos-bootc/bootc-image-builder:latest \
  --type qcow2 \
  --local \
  ghcr.io/fudapy/otelaxos:stable
```

---

## Cambio entre `:testing` y `:stable`

- **Pasar de `stable` a `testing`:**
  ```bash
  sudo bootc switch ghcr.io/fudapy/otelaxos:testing
  sudo systemctl reboot
  ```
- **Volver de `testing` a `stable`:**
  ```bash
  sudo bootc switch ghcr.io/fudapy/otelaxos:stable
  sudo systemctl reboot
  ```
- **Actualizar el canal actual:**
  ```bash
  sudo bootc upgrade
  sudo systemctl reboot
  ```

---

## Rollback

Otelax OS preserva la imagen anterior gracias a `bootc`. Si una actualización presenta problemas:

```bash
sudo bootc rollback
sudo systemctl reboot
```

También puedes seleccionar el despliegue anterior directamente desde el menú de arranque (GRUB).

---

## Uso de GPU NVIDIA con `prime-run` (PRIME Offload)

En portátiles híbridos (Intel iGPU + NVIDIA dGPU, como Intel UHD + NVIDIA GeForce GTX 1650), el escritorio Hyprland corre sobre la iGPU Intel por defecto para minimizar consumo de RAM y batería.

Para ejecutar un juego o aplicación específica en la GPU NVIDIA:

```bash
prime-run <comando> [argumentos...]
```

Ejemplo en Steam (Opciones de lanzamiento del juego):

```text
prime-run gamemoderun mangohud %command%
```

`prime-run` exporta `__NV_PRIME_RENDER_OFFLOAD=1`, `__VK_LAYER_NV_optimus=NVIDIA_only` y `__GLX_VENDOR_LIBRARY_NAME=nvidia`.

---

## Primer arranque y logs

Al iniciar el sistema por primera vez, el servicio `otelax-firstboot.service` ejecuta `/usr/bin/otelax-firstboot` una vez disponible la red (`network-online.target`):

1. **Detección de GPU (`lspci`):** identifica modo `intel`, `nvidia` o `hybrid` y verifica `nvidia-drm.modeset=1` en `/proc/cmdline`.
2. **Waydroid / `binderfs`:** monta `/dev/binderfs` y habilita `waydroid-container.service`.
3. **ProtonUp-Qt:** agrega Flathub e instala `net.davidotek.pupgui2` vía Flatpak.
4. **Antigravity Hub:** resuelve dinámicamente la última versión para Linux x64 desde `https://antigravity.google/download/linux`, valida descarga completa (`Content-Length` y `tar -tzf`) e integridad de transporte (`x-goog-hash` CRC32C), instala en `/var/opt/antigravity` y enlaza `/usr/bin/antigravity-hub`.

Cada paso es independiente: si Waydroid o Flatpak fallan, se registra un `WARNING` y el proceso continúa. El marcador `/var/lib/otelax/firstboot.done` solo se crea cuando los pasos requeridos (detección GPU y Antigravity Hub) finalizan correctamente; en caso contrario se reintenta en el siguiente arranque.

- **Log completo del primer arranque y actualizaciones:** `/var/log/otelax-firstboot.log`
- **Estado del servicio systemd:** `systemctl status otelax-firstboot.service` y `journalctl -u otelax-firstboot.service`

---

## Actualización de Antigravity Hub

Para actualizar Antigravity Hub en cualquier momento (reemplazo atómico con respaldo y rollback local ante fallos):

```bash
sudo otelax-update-antigravity
```

Opciones útiles:
- `sudo otelax-update-antigravity --dry-run` — muestra la versión disponible sin modificar el sistema.
- `sudo otelax-update-antigravity --force` — fuerza reinstalación aunque coincida la versión.
- `sudo otelax-update-antigravity --sha256 <hash>` — valida además contra un hash SHA-256 proporcionado por el usuario.

---

## Reporte de bugs

Abre un issue en `https://github.com/FUDAPY/OtelaxOs/issues` indicando:

1. Canal y versión de imagen (`bootc status`).
2. Modelo de CPU/GPU (`lspci | grep -iE 'vga|3d|display'`).
3. Pasos exactos para reproducir el problema.
4. Fragmento relevante de `/var/log/otelax-firstboot.log` o `journalctl -b -p err`.

> **Seguridad al reportar bugs:** Nunca pegues tokens, contraseñas, llaves SSH, archivos `.env`, correos privados ni identificadores personales en los issues o logs adjuntos. Revisa y redacta cualquier dato sensible antes de publicar.

---

## Licencia

Ver archivo [LICENSE](LICENSE).

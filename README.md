# 🐧 Otelax OS

**Distribución de escritorio Linux inmutable, ligera y solo Wayland para programadores y gamers, basada en Fedora Atomic (`bootc`) e Hyprland.**

[![Build](https://github.com/FUDAPY/OtelaxOs/actions/workflows/build.yml/badge.svg)](https://github.com/FUDAPY/OtelaxOs/actions/workflows/build.yml)
[![Test](https://github.com/FUDAPY/OtelaxOs/actions/workflows/test.yml/badge.svg)](https://github.com/FUDAPY/OtelaxOs/actions/workflows/test.yml)
[![Promote to Stable](https://github.com/FUDAPY/OtelaxOs/actions/workflows/promote.yml/badge.svg)](https://github.com/FUDAPY/OtelaxOs/actions/workflows/promote.yml)
[![Build Netinstall ISO](https://github.com/FUDAPY/OtelaxOs/actions/workflows/iso.yml/badge.svg)](https://github.com/FUDAPY/OtelaxOs/actions/workflows/iso.yml)

**Desarrollador:** Giuliano Catella - Grupo Otelax Holding Paraguay, División Tecnológica ZETTI DIGITAL PY — https://zetti.grupooh.online/  
**Repositorio:** `https://github.com/FUDAPY/OtelaxOs`

---

## 📋 Resumen ejecutivo

**Otelax OS** es una distribución de escritorio atómica de bajo consumo de RAM diseñada para desarrolladores y jugadores en equipos `x86_64` (incluyendo portátiles híbridos Intel iGPU + NVIDIA dGPU). Está construida sobre **Fedora Atomic 45 (`bootc` + `rpm-ostree`)** con **Hyprland** como único compositor Wayland, módulos del kernel **NVIDIA Open** precompilados dentro de la imagen y despliegue atómico con rollback garantizado vía `bootc`.

---

## ⚙️ Especificaciones técnicas

| Componente | Especificación verificada en el repositorio |
| :--- | :--- |
| **Base del sistema** | `ghcr.io/ublue-os/base-main:45` (Fedora Atomic 45, `bootc`, `rpm-ostree`, kernel `7.3.8-300.fc45.x86_64`) |
| **Escritorio (Wayland)** | `greetd` + `tuigreet` → `start-hyprland` · **Hyprland `0.57.2`** con configuración Lua (`hyprland.lua`, COPR `sdegler/hyprland`, respaldo `lionheartp/Hyprland`), `waybar`, `fuzzel`, `mako`, `foot`, `grim`, `slurp`, `hyprpaper`, `hyprlock`, `hypridle` |
| **Tienda de aplicaciones** | **JAJOGUA** (`/usr/bin/jajogua`, `jajogua.desktop`): tienda propia en GTK4 + libadwaita sobre Flathub (`--user`) |
| **GPU (Intel, AMD y NVIDIA)** | NVIDIA Open precompilado desde `ghcr.io/ublue-os/akmods-nvidia-open:main-45` (`kmod-nvidia` + userspace estilo negativo17) + `libva-nvidia-driver`; Mesa Intel y AMD (`amdgpu`, `amd-gpu-firmware`, `x86_64` e `i686`); `nvidia-drm.modeset=1` declarativo en `/usr/lib/bootc/kargs.d/10-nvidia.toml`; wrappers `/usr/bin/gpu-run` y `/usr/bin/prime-run` |
| **Editor del sistema** | **VSCodium (`codium`)** desde el repositorio RPM oficial (sin VS Code propietario de Microsoft) |
| **Programación** | `podman` (`podman.socket` activo), `podman-compose`, `buildah`, `skopeo`, `git`, `python3`, `nodejs`, `npm`, `rust`, `cargo`, `golang`, `gcc`, `gcc-c++`, `clang`, `make`, `cmake` |
| **Gaming** | `steam`, `mangohud`, `gamemode`, `vulkan-loader`, drivers Mesa `i686`; **ProtonUp-Qt** vía Flatpak (`net.davidotek.pupgui2`) en primer arranque; acceso directo web **ProtonDB** (`protondb.desktop`) |
| **Android** | `waydroid` con montaje de `binderfs` (`/dev/binderfs`) y activación de `waydroid-container.service` en primer arranque |
| **IA (Orquestación)** | **Google Antigravity Hub** (`antigravity-hub`): **no se incluye en la imagen**; se instala en primer arranque en `/var/opt/antigravity` (expuesto en `/usr/bin/antigravity-hub`) |

---

## 📦 Descargas y cambio de imagen

| Canal | Imagen OCI | Estado |
| :--- | :--- | :--- |
| **Estable (`:stable`)** | `ghcr.io/fudapy/otelaxos:stable` | ✅ Publicado en GHCR *(promovido automáticamente tras pasar `Build` y `Test` en `main`)* |
| **Testing (`:testing`)** | `ghcr.io/fudapy/otelaxos:testing` | ✅ Publicado en GHCR *(imagen más reciente compilada en CI)* |

### Instalar o cambiar de canal (`bootc switch`)

Para instalar o cambiar a la rama **estable**:

```bash
sudo bootc switch ghcr.io/fudapy/otelaxos:stable
sudo systemctl reboot
```

Para instalar o cambiar a la rama **testing**:

```bash
sudo bootc switch ghcr.io/fudapy/otelaxos:testing
sudo systemctl reboot
```

Para actualizar el canal actual:

```bash
sudo bootc upgrade
sudo systemctl reboot
```

### Rollback (`bootc rollback`)

Si una actualización presenta problemas, vuelve al despliegue anterior de forma atómica:

```bash
sudo bootc rollback
sudo systemctl reboot
```

*(También puedes seleccionar el despliegue anterior desde el menú de arranque GRUB).*

---

## 💿 Instalador (ISO netinstall)

Otelax OS cuenta con una **ISO netinstall** basada en la ISO oficial de Fedora 45 (`Fedora-Everything-netinst-x86_64-45-1.4.iso`, verificada por SHA-256) con el Kickstart [kickstart/otelax.ks](kickstart/otelax.ks) incrustado mediante `mkksiso` ([scripts/build-iso.sh](scripts/build-iso.sh)).

- **Cómo funciona:** Anaconda arranca desde la ISO en modo interactivo (idioma, teclado, zona horaria, particionado y cuenta de usuario) y está configurado para descargar e instalar la imagen OCI por red directamente desde `ghcr.io/fudapy/otelaxos:stable` mediante `bootc` *(instalación de punta a punta pendiente de verificar)*.
- **Estado de distribución:** actualmente la ISO y su archivo `.sha256` se generan automáticamente en GitHub Actions (`Build Netinstall ISO`) como **artifact temporal de 7 días**. **No existe todavía una GitHub Release pública.**

---

## 🛍️ Tienda JAJOGUA

**JAJOGUA** (`/usr/bin/jajogua`, lanzador en el menú vía `/usr/share/applications/jajogua.desktop`) es la tienda de aplicaciones propia de Otelax OS en **GTK4 + libadwaita**:

- **Fuente:** **Flathub** en modo usuario (`flatpak --user`, sin requerir permisos de `root`).
- **Apps de sistema en solo lectura:** las aplicaciones Flatpak instaladas a nivel `--system` se muestran en solo lectura con la etiqueta `"Sistema"` y no se desinstalan desde JAJOGUA.
- **Catálogo híbrido:** la búsqueda offline opera sobre el índice AppStream local (requiere sincronizar el catálogo con el botón **Sincronizar** o `flatpak update --user --appstream`); los detalles extendidos se consultan bajo demanda por HTTPS a la API v2 de Flathub.
- **Pendiente:** categorías curadas para programación y gaming (Fase 10d).

---

## 🚀 Primer arranque

Al iniciar por primera vez con red disponible (`network-online.target`), `otelax-firstboot.service` ejecuta `/usr/bin/otelax-firstboot` sin invocar `rpm-ostree`:

1. **Detección de GPU (`lspci`):** identifica modo `intel`, `nvidia` o `hybrid` y verifica `nvidia-drm.modeset=1` en `/proc/cmdline`.
2. **Waydroid / `binderfs`:** verifica `/proc/filesystems`, monta `/dev/binderfs` (con `modprobe binder_linux` solo como respaldo no fatal) y habilita `waydroid-container.service`.
3. **ProtonUp-Qt:** habilita Flathub e instala el Flatpak `net.davidotek.pupgui2`.
4. **Antigravity Hub:** resuelve dinámicamente la versión actual para Linux x64 desde `https://antigravity.google/download/linux`, verifica descarga completa (`Content-Length` + `tar -tzf`) e integridad de transporte (`x-goog-hash` CRC32C), extrae en `/var/opt/antigravity` y enlaza `/usr/bin/antigravity-hub`.

Cada paso es independiente: si Waydroid o Flatpak fallan, se registra `WARNING` y el proceso continúa. El marcador `/var/lib/otelax/firstboot.done` solo se crea si los pasos requeridos (detección GPU y Antigravity Hub) pasan; si no, el servicio reintenta en el siguiente arranque.

- **Log completo:** `/var/log/otelax-firstboot.log`
- **Estado del servicio:** `systemctl status otelax-firstboot.service` y `journalctl -u otelax-firstboot.service`

---

## 🧪 Calidad y verificación

| Verificación | Qué valida | Estado actual |
| :--- | :--- | :--- |
| **Build OCI (`build.yml`)** | Construcción del `Containerfile`, compuerta estricta de versión `hyprland` (`0.57.2`), ausencia de binarios propietarios y `bootc container lint` | ✅ En verde en GitHub Actions |
| **ShellCheck (`test.yml`)** | Análisis estático (`shellcheck -x`) sobre los scripts de build, primer arranque y pruebas | ✅ En verde (`exit 0`) |
| **Unit Tests First-Boot (`tests/test-firstboot-unit.sh`)** | 9 pruebas unitarias con mocks: Intel-only, híbrido Intel+NVIDIA, `--dry-run`, idempotencia, fallo de descarga, tarball corrupto, ausencia de `rpm-ostree`, actualización atómica/rollback y resiliencia ante fallo de Flatpak | ✅ 9/9 en verde |
| **Smoke Test QEMU (`tests/qemu-smoke-test.sh`)** | Generación de disco `qcow2` con `image-builder-cli`, arranque UEFI+KVM en QEMU, `nvidia-drm.modeset=1`, `otelax-firstboot --dry-run`, verificación de versión `0.57.2` y sintaxis Lua (`Hyprland --verify-config` sobre `hyprland.lua`) y Electron sandbox | ✅ En verde en GitHub Actions |
| **Build Netinstall ISO (`iso.yml`)** | Validación del Kickstart (`ksvalidator -v F45`), generación de la ISO netinstall con `mkksiso` (en VM Fedora 45 Cloud), arranque en QEMU verificando inicio de Anaconda sin error de comando `bootc` y publicación de artifact (7 días) | ✅ En verde en GitHub Actions |
| **Fase 10a — `gpu-run` (`tests/test-gpu-run.sh`)** | Detección de Intel, AMD, NVIDIA e híbridos con `lspci` simulado, `DRI_PRIME`, delegación a `prime-run` y preservación de exit codes | ✅ pruebas locales (7/7) · ⏳ no conectadas a CI · ⏳ pendiente de hardware real |
| **Fase 10b — Módulo Red y Wi-Fi (`tests/test-panel-network.py`)** | Backend `nmcli` (`system_files/usr/lib/otelax-panel/network.py` y `ui_network.py`): parseo terse, SSIDs con espacios, abiertas/protegidas, sin adaptador, `nmcli` ausente, contraseña incorrecta *(aún sin punto de entrada en el menú)* | ✅ pruebas locales (8/8) · ⏳ no conectadas a CI · ⏳ pendiente de hardware real |
| **Fase 10c — Tienda JAJOGUA MVP (`tests/test-jajogua.py`)** | Parser offline AppStream XML/gzip, búsqueda offline, Flathub API v2, `flatpak --user` y solo lectura de apps `--system` | ✅ pruebas locales (8/8) · ⏳ no conectadas a CI · ⏳ pendiente de hardware real |

> **Pendiente en hoja de ruta inmediata:** Fase 10d (categorías curadas de JAJOGUA para programación y gaming) e integrador del panel de control (punto de entrada único en el menú para GPU, Red y Actualizaciones).
>
> **Limitaciones y elementos NO verificados en hardware real:**
> - **Arranque real del compositor Hyprland:** NO cubierto en CI (el smoke test solo valida versión `0.57.2` y sintaxis de `hyprland.lua` con `--verify-config`).
> - **Instalación completa a disco desde la ISO netinstall:** fuera de alcance en CI (CI solo verifica arranque de Anaconda y ausencia de error en el comando `bootc`).
> - **GPUs físicas AMD y NVIDIA:** rendimiento y selección real de dispositivo con `DRI_PRIME` (`gpu-run`) y `prime-run`.
> - **Red Wi-Fi real y Polkit en sesión:** escaneo/conexión real y diálogos de autenticación Polkit vía `hyprpolkitagent`.
> - **JAJOGUA en sesión gráfica:** renderizado GTK4 + libadwaita en Hyprland, sincronización real con Flathub e instalación/desinstalación real de apps `--user`.

---

## 🛠️ Uso técnico

### Detección de GPU (`gpu-run` y `prime-run`)

El escritorio corre sobre la GPU integrada por defecto. Para consultar la GPU detectada y la estrategia de descarga sin lanzar ningún programa:

```bash
gpu-run
```

Para ejecutar una aplicación o juego en la GPU secundaria detectada automáticamente (Intel, AMD o NVIDIA):

```bash
gpu-run <comando> [argumentos...]
```

- **Intel o AMD secundaria (híbrido AMD+Intel / multi-GPU Mesa):** `gpu-run` exporta `DRI_PRIME=<vendor:device>!` (OpenGL y Vulkan).
- **dGPU NVIDIA con iGPU Intel o AMD:** `gpu-run` delega automáticamente en `/usr/bin/prime-run`.
- **GPU única o sin GPU:** `gpu-run` ejecuta el comando directamente sin modificar variables.

También puedes invocar `/usr/bin/prime-run` directamente para forzar el offload NVIDIA (`__NV_PRIME_RENDER_OFFLOAD=1`, `__VK_LAYER_NV_optimus=NVIDIA_only`, `__GLX_VENDOR_LIBRARY_NAME=nvidia`):

```bash
prime-run <comando> [argumentos...]
```

Ejemplo en Steam (*Opciones de lanzamiento*):

```text
gpu-run gamemoderun mangohud %command%
```

### Actualizar Antigravity Hub

```bash
sudo otelax-update-antigravity
```

Opciones disponibles:
- `--dry-run`: resuelve la versión actual sin modificar el sistema.
- `--force`: reinstala aunque coincida la versión instalada.
- `--sha256 <hash>`: valida además contra un hash SHA-256 provisto manualmente.

### Reportar bugs

Abre un issue en `https://github.com/FUDAPY/OtelaxOs/issues` incluyendo:
1. Salida de `bootc status`.
2. Salida de `lspci | grep -iE 'vga|3d|display'`.
3. Pasos exactos para reproducir el problema.
4. Fragmento relevante de `/var/log/otelax-firstboot.log` o `journalctl -b -p err`.

> **Privacidad:** Nunca publiques tokens, contraseñas, llaves SSH, archivos `.env` ni datos personales en issues o logs adjuntos.

---

## ⚖️ Licencia y avisos

- **Licencia de Otelax OS:** Ver [LICENSE](LICENSE).
- **Aviso sobre Google Antigravity Hub:** Antigravity Hub es software propietario (`LicenseRef-Google-Antigravity`). **No se incluye ni se redistribuye ningún binario propietario en la imagen OCI de Otelax OS.** El instalador de primer arranque lo descarga directamente desde la fuente oficial de Google (`https://antigravity.google/download/linux`) en el equipo del usuario. Google no publica hash oficial ni firma criptográfica para el tarball; el instalador realiza chequeo de descarga completa (`Content-Length` y `tar -tzf`) y control de integridad de transporte (`x-goog-hash` CRC32C), no verificación de autenticidad criptográfica.

# Otelax OS

**Distribución de escritorio Linux inmutable, ligera y solo Wayland para programadores y gamers, basada en Fedora Atomic (`bootc`) e Hyprland.**

[![Build](https://github.com/FUDAPY/OtelaxOs/actions/workflows/build.yml/badge.svg)](https://github.com/FUDAPY/OtelaxOs/actions/workflows/build.yml)
[![Test](https://github.com/FUDAPY/OtelaxOs/actions/workflows/test.yml/badge.svg)](https://github.com/FUDAPY/OtelaxOs/actions/workflows/test.yml)
[![Promote to Stable](https://github.com/FUDAPY/OtelaxOs/actions/workflows/promote.yml/badge.svg)](https://github.com/FUDAPY/OtelaxOs/actions/workflows/promote.yml)
[![Build Netinstall ISO](https://github.com/FUDAPY/OtelaxOs/actions/workflows/iso.yml/badge.svg)](https://github.com/FUDAPY/OtelaxOs/actions/workflows/iso.yml)
[![Build Live ISO](https://github.com/FUDAPY/OtelaxOs/actions/workflows/iso-live.yml/badge.svg)](https://github.com/FUDAPY/OtelaxOs/actions/workflows/iso-live.yml)

**Desarrollador:** Giuliano Catella - Grupo Otelax Holding Paraguay, División Tecnológica ZETTI DIGITAL PY — https://zetti.grupooh.online/  
**Repositorio:** `https://github.com/FUDAPY/OtelaxOs`

---

## Resumen ejecutivo

**Otelax OS** es una distribución de escritorio atómica de bajo consumo de RAM diseñada para desarrolladores y jugadores en equipos `x86_64` (incluyendo portátiles híbridos Intel iGPU + NVIDIA dGPU). Está construida sobre **Fedora Atomic 45 (`bootc` + `rpm-ostree`)** con **Hyprland** como único compositor Wayland, módulos del kernel **NVIDIA Open** precompilados dentro de la imagen y despliegue atómico con rollback garantizado vía `bootc`.

---

## Especificaciones técnicas

| Componente | Especificación verificada en el repositorio |
| :--- | :--- |
| **Base del sistema** | `ghcr.io/ublue-os/base-main:45` (Fedora Atomic 45, `bootc`, `rpm-ostree`, kernel `7.3.11-300.fc45.x86_64`) |
| **Escritorio (Wayland)** | `greetd` + `tuigreet` → `start-hyprland` · **Hyprland `0.57.2`** con configuración Lua (`hyprland.lua`, teclado `latam` por defecto, COPR `sdegler/hyprland`, respaldo `lionheartp/Hyprland`), barra superior flotante (`waybar` con `wlr/taskbar`, Wi-Fi, Bluetooth, volumen, CPU/RAM, batería, `tray` y acceso rápido a `otelax-panel`), menú de inicio estilo Windows 11 (`otelax-menu`, apps recientes/instaladas, búsqueda y Suspender/Reiniciar/Apagar), dock inferior flotante (`otelax-dock`, GTK4 + `gtk4-layer-shell` con zona exclusiva), reloj grande en español (`otelax-desktop-clock`), iconos/carpetas en escritorio (`pcmanfm-qt --desktop` + `layer-shell-qt`, tema `Papirus-Dark`), botones de ventana (`min/max/cerrar`), `foot` (tema oscuro + CSD), `fuzzel`, `mako`, `grim`, `slurp`, `hyprpaper` (respaldo), `hyprlock`, `hypridle` |
| **Aplicaciones de uso diario** | **Firefox** (Wayland nativo, fijado en el dock), **LibreOffice en español** (`writer`, `calc`, `impress`, `draw`, `langpack-es`), soporte de archivos comprimidos **`.rar`, `.tar.*`, `.zip`, `.7z`** (`unar`, `7zip`, `file-roller`, `thunar-archive-plugin`), montaje automático de USB/MTP/SMB (`gvfs`, `gvfs-mtp`, `gvfs-smb`, `thunar-volman`) y visor de imágenes **`loupe`** |
| **Periféricos e impresoras** | USB4/Thunderbolt (`bolt`), cámaras y teléfonos (`gvfs-gphoto2`, `gvfs-afc`), impresoras USB y de red (`cups`, `cups-browsed`, `avahi-daemon`, `system-config-printer`) y reglas udev para mandos (`steam-devices`) |
| **Asistente de voz** | **Otelax Voz** (`/usr/bin/otelax-voice`, `otelax-voice.desktop`, atajo `Super + A` y fijado en el dock): motor de intenciones en español con lista blanca segura (apps, volumen, brillo, hora/fecha, bloqueo y energía con confirmación), captura con `pw-record`, síntesis `espeak-ng -v es-419` y detección automática de motores STT locales (`whisper-cli`, `whisper` o `hex`) |
| **Identidad visual** | Plymouth con logotipo propio (`/usr/share/pixmaps/otelax-watermark.png` y `/usr/share/pixmaps/otelax-logo.png`), saludo `Otelax OS` en `tuigreet`, `/usr/lib/os-release` (`Otelax OS 45`, `ID_LIKE="fedora"`) y fondo `/usr/share/backgrounds/otelax/wallpaper.png` configurado en `hyprpaper` |
| **Tienda de aplicaciones** | **JAJOGUA** (`/usr/bin/jajogua`, `jajogua.desktop`): tienda propia en GTK4 + libadwaita (modo oscuro por defecto) sobre Flathub (`--user`), en **vista cuadriculada** con tarjetas, recuadros de iconos cacheados por HTTPS y tres pestañas: «Curadas» (Programación y Gaming en `curated.json`), «Recientes» (API v2 de Flathub) y «Explorar» |
| **Centro de configuración** | **Otelax Settings** (`/usr/bin/otelax-panel`, `otelax-panel.desktop`): centro unificado en GTK4 + libadwaita (`Adw.NavigationSplitView`, modo oscuro/claro/automático, logotipo oficial, botones de ventana a la izquierda, buscador global por sinónimos y **13 categorías**: Inicio, Sistema, Bluetooth y dispositivos, Red e Internet, Personalización, Aplicaciones, Cuentas, Hora e idioma, Gaming, Accesibilidad, Privacidad y seguridad, Actualizaciones y sistema y Herramientas avanzadas). Incluye panel rápido separado **Otelax Quick Settings** (`/usr/bin/otelax-quick-settings`, `gtk4-layer-shell`, integrado en Waybar y `Super + A`) |
| **GPU (Intel, AMD y NVIDIA)** | NVIDIA Open precompilado desde `ghcr.io/ublue-os/akmods-nvidia-open:main-45` (`kmod-nvidia` + userspace estilo negativo17) + `libva-nvidia-driver`; Mesa Intel y AMD (`amdgpu`, `amd-gpu-firmware`, `x86_64` e `i686`); `nvidia-drm.modeset=1` declarativo en `/usr/lib/bootc/kargs.d/10-nvidia.toml`; wrappers `/usr/bin/gpu-run` y `/usr/bin/prime-run` |
| **Editor del sistema** | **VSCodium (`codium`)** desde el repositorio RPM oficial (sin VS Code propietario de Microsoft) |
| **Programación** | `podman` (`podman.socket` activo), `podman-compose`, `buildah`, `skopeo`, `git`, `python3`, `nodejs`, `npm`, `rust`, `cargo`, `golang`, `gcc`, `gcc-c++`, `clang`, `make`, `cmake` |
| **Gaming** | `steam`, `mangohud`, `gamemode`, `vulkan-loader`, drivers Mesa `i686`; **ProtonUp-Qt** vía Flatpak (`net.davidotek.pupgui2`) en primer arranque; acceso directo web **ProtonDB** (`protondb.desktop`) |
| **Android** | `waydroid` con montaje de `binderfs` (`/dev/binderfs`) y activación de `waydroid-container.service` en primer arranque |
| **IA (Orquestación)** | **Google Antigravity Hub** (`antigravity-hub`): **no se incluye en la imagen**; se instala en primer arranque en `/var/opt/antigravity` (expuesto en `/usr/bin/antigravity-hub`) |

---

## Descargas y cambio de imagen

| Canal | Imagen OCI | Estado |
| :--- | :--- | :--- |
| **Estable (`:stable`)** | `ghcr.io/fudapy/otelaxos:stable` | Publicado en GHCR *(promovido automáticamente tras pasar `Build` y `Test` en `main`)* |
| **Testing (`:testing`)** | `ghcr.io/fudapy/otelaxos:testing` | Publicado en GHCR *(imagen más reciente compilada en CI)* |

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

## Instaladores (ISO netinstall e ISO Live UEFI)

### ISO netinstall

Otelax OS cuenta con una **ISO netinstall** basada en la ISO oficial de Fedora 45 (`Fedora-Everything-netinst-x86_64-45-1.4.iso`, verificada por SHA-256) con el Kickstart [kickstart/otelax.ks](kickstart/otelax.ks) incrustado mediante `mkksiso` ([scripts/build-iso.sh](scripts/build-iso.sh)).

- **Cómo funciona:** Anaconda arranca desde la ISO en modo interactivo (idioma, teclado, zona horaria, particionado y cuenta de usuario) y descarga e instala la imagen OCI por red directamente desde `ghcr.io/fudapy/otelaxos:stable` mediante `bootc` *(instalación completa verificada en QEMU local)*.
- **Estado de distribución:** la ISO (~1.2 GB) y su archivo `.sha256` se generan automáticamente en GitHub Actions (`Build Netinstall ISO`) como **artifact temporal de 7 días**. **No existe todavía una GitHub Release pública.**

### ISO Live UEFI

Otelax OS dispone de una **ISO Live UEFI** (`x86_64`) construida a partir de `ghcr.io/fudapy/otelaxos:stable` con `ublue-os/titanoboa` vía [.github/workflows/iso-live.yml](.github/workflows/iso-live.yml) ([live/Containerfile.live](live/Containerfile.live), [live/iso.yaml](live/iso.yaml), [live/greetd-live.toml](live/greetd-live.toml)).

- **Cómo funciona:** arranca una sesión en vivo con inicio automático del usuario `liveuser` hacia Hyprland (con respaldo en `greetd` / `tuigreet`). El menú GRUB2 incluye la entrada estándar (`Otelax OS Live (Hyprland)`) y una entrada segura (`Otelax OS Live (Graficos basicos / nomodeset)`).
- **Estado de distribución:** se genera bajo demanda (`workflow_dispatch`) y se publica como artifact `otelax-os-live-iso` (~4.62 GiB, retención de 7 días) con archivo `.sha256`.

> **Nota sobre GitHub Releases:** GitHub Releases impone un límite máximo de **2 GiB por archivo**. La ISO netinstall (~1.2 GB) cabe en un único archivo; la ISO Live UEFI (~4.62 GiB) requiere dividirse en partes menores a 2 GiB (por ejemplo, `.part-aa`, `.part-ab`, `.part-ac` con su `.sha256`) para publicarse en GitHub Releases.

---

## Tienda JAJOGUA

**JAJOGUA** (`/usr/bin/jajogua`, lanzador en el menú vía `/usr/share/applications/jajogua.desktop`) es la tienda de aplicaciones propia de Otelax OS en **GTK4 + libadwaita** (modo oscuro por defecto) con **vista cuadriculada de tarjetas y recuadros de iconos**:

- **Fuente:** **Flathub** en modo usuario (`flatpak --user`, sin requerir permisos de `root`). Las aplicaciones Flatpak instaladas a nivel `--system` se muestran en solo lectura con la etiqueta `"Sistema (solo lectura)"` y no se desinstalan desde JAJOGUA.
- **Iconos y caché:** carga asíncrona desde AppStream local o Flathub API v2 (HTTPS) con caché en `~/.cache/jajogua/icons/` e icono de respaldo.
- **Pestaña «Curadas»:** categorías **Programación** y **Gaming** definidas en `curated.json`, con insignia explícita de verificación en Flathub (`Verificada en Flathub` / `Sin verificación de Flathub`).
- **Pestaña «Recientes»:** consulta en segundo plano las aplicaciones actualizadas recientemente en Flathub vía API v2 (`/api/v2/collection/recently-updated`) con fallback limpio sin conexión.
- **Pestaña «Explorar»:** catálogo híbrido con índice AppStream local para búsqueda offline (sincronizable con el botón **Sincronizar** o `flatpak update --user --appstream`) y consulta bajo demanda por HTTPS a la API v2 de Flathub para detalles extendidos.

---

## Otelax Settings y Quick Settings

**Otelax Settings** (`/usr/bin/otelax-panel`, `Super + I`, lanzador `/usr/share/applications/otelax-panel.desktop`) es el centro de configuración unificado de Otelax OS en **GTK4 + libadwaita** (`Adw.NavigationSplitView`), con fuente única de preferencias en `~/.config/otelax-settings/config.json` (con migración automática desde configuraciones previas), **buscador global por sinónimos**, **tema oscuro/claro/automático** y **13 categorías**:

- **Inicio:** tarjeta del dispositivo, estado `bootc`, 6 accesos rápidos y estado del sistema.
- **Sistema:** información del equipo, pantallas/monitores (`hyprctl`), audio (`wpctl`), No molestar (`makoctl`), almacenamiento (`df`), batería/perfil de energía (`upower`/`powerprofilesctl`) y espacios de trabajo.
- **Bluetooth y dispositivos:** Bluetooth (`bluetoothctl`), mouse/touchpad/teclado, impresoras CUPS (`lpstat` + `system-config-printer`), USB (`lsusb`), Thunderbolt (`boltctl`), cámaras y mandos.
- **Red e Internet:** Wi-Fi/Ethernet (`nmcli`), perfiles guardados, VPN, DNS, punto de acceso y estado del firewall (`firewall-cmd`).
- **Personalización:** tema, acento, fondo, redondeo, gaps, animaciones, posición de botones de ventana (izquierda/derecha), tema de iconos, tamaño de cursor, opacidad, sonidos y acceso a `hyprland.lua`.
- **Aplicaciones:** aplicaciones predeterminadas (`xdg-mime`), Flatpaks instalados (sistema solo lectura), inicio de usuario y acceso directo a **JAJOGUA**.
- **Cuentas:** cuenta actual, usuarios locales, grupo `wheel`/`sudo`, gestor `greetd` y cambio de contraseña mediante `pkexec`.
- **Hora e idioma:** fecha/hora/zona horaria/NTP (`pkexec timedatectl`) e idioma del sistema (`pkexec localectl`).
- **Gaming:** estado de Steam, GameMode, MangoHud, detección de GPU (`gpu-run`/`prime-run`) y mandos.
- **Accesibilidad:** escala de texto, alto contraste y estado de herramientas de asistencia.
- **Privacidad y seguridad:** firewall, SSH, cámaras, usuarios privilegiados y registro de auditoría local de Polkit (`0600`, sin contraseñas).
- **Actualizaciones y sistema:** estado `bootc`, **`bootc upgrade`**, cambio entre `:stable` y `:testing`, `rollback` (siempre con confirmación previa y `pkexec`) y estado de Antigravity Hub.
- **Herramientas avanzadas:** terminal `foot`, toolchains de desarrollo, servicios `systemd` y advertencias recientes de `journalctl`.

**Otelax Quick Settings** (`/usr/bin/otelax-quick-settings`, `Super + A` o clic en los módulos de red/Bluetooth/volumen/panel de Waybar) es un panel emergente ligero en `gtk4-layer-shell` para controles inmediatos (Wi-Fi, Bluetooth, Modo oscuro, No molestar, VPN, Modo avión, volumen, micrófono, brillo, batería, bloqueo y acceso a Otelax Settings), sanitizando `LD_PRELOAD` antes de lanzar aplicaciones.

### Atajos principales de Hyprland

| Atajo | Acción |
| :--- | :--- |
| `Super + I` | Otelax Settings |
| `Super + A` | Otelax Quick Settings |
| `Super + Shift + A` | Otelax Voz |
| `Super + Space` | Otelax Menu |
| `Super + S` | Búsqueda (`fuzzel`) |
| `Super + E` | Thunar (archivos) |
| `Super + D` | Mostrar escritorio |
| `Super + L` | Bloquear sesión (`hyprlock`) |
| `Alt + Tab` | Cambiar ventana |
| `Ctrl + Alt + T` / `Super + Enter` | Terminal (`foot`) |

---

## Primer arranque

Al iniciar por primera vez con red disponible (`network-online.target`), `otelax-firstboot.service` ejecuta `/usr/bin/otelax-firstboot` sin invocar `rpm-ostree`:

1. **Detección de GPU (`lspci`):** identifica modo `intel`, `nvidia` o `hybrid` y verifica `nvidia-drm.modeset=1` en `/proc/cmdline`.
2. **Waydroid / `binderfs`:** verifica `/proc/filesystems`, monta `/dev/binderfs` (con `modprobe binder_linux` solo como respaldo no fatal) y habilita `waydroid-container.service`.
3. **ProtonUp-Qt:** habilita Flathub e instala el Flatpak `net.davidotek.pupgui2`.
4. **Antigravity Hub:** resuelve dinámicamente la versión actual para Linux x64 desde `https://antigravity.google/download/linux`, verifica descarga completa (`Content-Length` + `tar -tzf`) e integridad de transporte (`x-goog-hash` CRC32C), extrae en `/var/opt/antigravity` y enlaza `/usr/bin/antigravity-hub`.

Cada paso es independiente: si Waydroid o Flatpak fallan, se registra `WARNING` y el proceso continúa. El marcador `/var/lib/otelax/firstboot.done` solo se crea si los pasos requeridos (detección GPU y Antigravity Hub) pasan; si no, el servicio reintenta en el siguiente arranque.

- **Log completo:** `/var/log/otelax-firstboot.log`
- **Estado del servicio:** `systemctl status otelax-firstboot.service` y `journalctl -u otelax-firstboot.service`

---

## Calidad y verificación

Estado verificado en `origin/main` (`36468e0`):

| Verificación | Qué valida | Estado actual |
| :--- | :--- | :--- |
| **Build OCI (`build.yml`, run `52969907223`, `36468e0`)** | Construcción del `Containerfile`, compuerta estricta de versión `hyprland` (`0.57.2`), identidad visual de Otelax OS, paquetes de escritorio, periféricos/impresoras, Otelax Voz, ausencia de binarios propietarios y `bootc container lint` | `success` |
| **Test (`test.yml`, run `52972608522`, `36468e0`) — Unitarias y ShellCheck** | `shellcheck -x` OK y 83 pruebas unitarias en `ubuntu-latest` y VM **Fedora 45** (`first-boot` 9, `gpu-run` 7, `panel network` 8, `JAJOGUA` 9, `JAJOGUA curadas` 9, `Otelax Panel` 16, `Pantalla/Audio/Bluetooth` 8, `Otelax Desktop` 12 y `Otelax Voz` 5) | `success` |
| **Smoke Test QEMU (`tests/qemu-smoke-test.sh`)** | Generación de disco `qcow2` con `image-builder-cli`, arranque UEFI+KVM en QEMU, `nvidia-drm.modeset=1`, `greetd.service` activo con usuario `greetd`, `otelax-firstboot --dry-run`, versión `0.57.2`, sintaxis Lua (`Hyprland --verify-config` sobre `hyprland.lua`) y Electron sandbox | `success` |
| **Promote to Stable (`promote.yml`, run `52975174523`, `36468e0`)** | Promoción del digest probado a `ghcr.io/fudapy/otelaxos:stable` | `success` |
| **Build Netinstall ISO (`iso.yml`, run `52975230787`, `36468e0`)** | Validación del Kickstart (`ksvalidator -v F45`), generación de la ISO netinstall con `mkksiso` (en VM Fedora 45 Cloud), arranque en QEMU verificando inicio de Anaconda sin error de comando `bootc` y publicación de artifact (7 días) | `success` |
| **Build Live ISO (`iso-live.yml`, run `52975236284`, `36468e0`)** | Construcción con `ublue-os/titanoboa`, verificación de layout (`/LiveOS/squashfs.img`, `/images/pxeboot/{vmlinuz,initrd.img}`, `/EFI/BOOT/{BOOTX64.EFI,grubx64.efi,mmx64.efi,grub.cfg}`), arranque UEFI básico y publicación del artifact `otelax-os-live-iso` (~4.62 GiB, 7 días) | `success` |

> **Limitaciones y elementos NO verificados en hardware físico real:**
> La validación realizada hasta la fecha es 100 % automatizada (pruebas unitarias + VM Fedora 45 + QEMU headless). Queda pendiente la prueba en **hardware físico real** antes de publicar la primera GitHub Release de la ISO netinstall:
> - **Arranque real del compositor Hyprland:** NO cubierto en CI (el smoke test solo valida versión `0.57.2` y sintaxis de `hyprland.lua` con `--verify-config`).
> - **Instalación completa a disco desde la ISO netinstall:** fuera de alcance en CI (CI solo verifica arranque de Anaconda y ausencia de error en el comando `bootc`).
> - **GPUs físicas AMD y NVIDIA:** rendimiento y selección real de dispositivo con `DRI_PRIME` (`gpu-run`) y `prime-run`.
> - **Red Wi-Fi real y Polkit en sesión:** escaneo/conexión real y diálogos de autenticación Polkit vía `hyprpolkitagent`.
> - **JAJOGUA y Otelax Panel en sesión gráfica:** renderizado GTK4 + libadwaita en Hyprland, sincronización real con Flathub, instalación/desinstalación real de apps `--user`, diálogo `pkexec` y `bootc switch` / `rollback`.

---

## Uso técnico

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

## Licencia y avisos

- **Licencia de Otelax OS:** Ver [LICENSE](LICENSE).
- **Aviso sobre Google Antigravity Hub:** Antigravity Hub es software propietario (`LicenseRef-Google-Antigravity`). **No se incluye ni se redistribuye ningún binario propietario en la imagen OCI de Otelax OS.** El instalador de primer arranque lo descarga directamente desde la fuente oficial de Google (`https://antigravity.google/download/linux`) en el equipo del usuario. Google no publica hash oficial ni firma criptográfica para el tarball; el instalador realiza chequeo de descarga completa (`Content-Length` y `tar -tzf`) y control de integridad de transporte (`x-goog-hash` CRC32C), no verificación de autenticidad criptográfica.

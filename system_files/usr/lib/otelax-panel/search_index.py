"""Otelax Settings - Global settings search index (pure Python, no GTK)."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from typing import List, Tuple


@dataclass(frozen=True)
class SearchItem:
    item_id: str
    section_id: str
    title: str
    subtitle: str
    keywords: Tuple[str, ...] = ()


SEARCH_ITEMS: Tuple[SearchItem, ...] = (
    SearchItem("home.overview", "home", "Inicio", "Resumen del equipo, estado y accesos rápidos", ("inicio", "home", "resumen", "dispositivo")),
    SearchItem("sys.display", "system", "Pantallas y monitores", "Cambiar resolución, Hz y escala", ("pantalla", "monitor", "resolucion", "hz", "escala", "brillo", "display")),
    SearchItem("sys.sound", "system", "Sonido", "Volumen, silencio y salidas PipeWire", ("sonido", "audio", "volumen", "mute", "microfono", "pipewire", "altavoces")),
    SearchItem("sys.notifications", "system", "Notificaciones", "Modo No molestar y avisos", ("notificaciones", "no molestar", "dnd", "mako", "avisos")),
    SearchItem("sys.storage", "system", "Almacenamiento", "Discos, particiones y espacio libre", ("almacenamiento", "disco", "espacio", "ssd", "particion", "storage")),
    SearchItem("sys.power", "system", "Energía y suspensión", "Batería, perfil y reposo", ("energia", "bateria", "suspension", "reposo", "power", "perfil")),
    SearchItem("sys.multitask", "system", "Multitarea y escritorios", "Espacios de trabajo de Hyprland", ("multitarea", "escritorios", "workspaces", "ventanas")),
    SearchItem("dev.bluetooth", "devices", "Bluetooth", "Activar Bluetooth y emparejar dispositivos", ("bluetooth", "auriculares", "emparejar", "bt", "inalambrico")),
    SearchItem("dev.mouse", "devices", "Mouse y touchpad", "Sensibilidad, aceleración y scroll natural", ("mouse", "raton", "touchpad", "puntero", "zurdo", "scroll")),
    SearchItem("dev.keyboard", "devices", "Teclado", "Distribución LATAM, ES y US", ("teclado", "keyboard", "latam", "distribucion", "layout")),
    SearchItem("dev.printers", "devices", "Impresoras", "Impresoras CUPS y agregar impresora", ("impresora", "cups", "escaner", "printer")),
    SearchItem("dev.usb", "devices", "USB, cámaras y mandos", "Periféricos USB, Thunderbolt y gamepads", ("usb", "thunderbolt", "camara", "mando", "gamepad", "joystick", "sd")),
    SearchItem("net.wifi", "network", "Wi-Fi", "Conectar a redes inalámbricas", ("wifi", "wi-fi", "red", "inalambrica", "internet", "ssid")),
    SearchItem("net.ethernet", "network", "Ethernet y VPN", "Conexiones cableadas, VPN y perfiles guardados", ("ethernet", "cable", "vpn", "perfiles", "redes guardadas")),
    SearchItem("net.dns", "network", "DNS y proxy", "Configuración avanzada de resolución y proxy", ("dns", "proxy", "servidor", "hotspot", "punto de acceso")),
    SearchItem("pers.theme", "personalization", "Temas y colores", "Modo oscuro, claro, automático y acento", ("tema", "oscuro", "claro", "acento", "color", "apariencia", "dark")),
    SearchItem("pers.wallpaper", "personalization", "Fondo de escritorio", "Cambiar imagen de fondo", ("fondo", "wallpaper", "imagen", "escritorio")),
    SearchItem("pers.chrome", "personalization", "Ventanas, bordes y animaciones", "Redondeo, gaps, botones izquierda/derecha, dock y waybar", ("bordes", "redondeo", "gaps", "animaciones", "botones", "dock", "waybar", "menu", "iconos", "fuente", "tipografia", "cursor", "transparencia", "sonidos")),
    SearchItem("apps.installed", "apps", "Aplicaciones instaladas", "Ver aplicaciones de escritorio y predeterminadas", ("aplicaciones", "apps", "predeterminadas", "inicio", "autostart")),
    SearchItem("apps.store", "apps", "Instalar aplicaciones (JAJOGUA)", "Abrir tienda Flathub y permisos Flatpak", ("instalar", "tienda", "jajogua", "flatpak", "flathub", "paquetes", "desinstalar")),
    SearchItem("acc.user", "accounts", "Usuarios y grupos", "Cuenta actual, grupo wheel y permisos sudo", ("usuario", "cuenta", "grupos", "sudo", "wheel", "admin", "permisos")),
    SearchItem("acc.password", "accounts", "Cambiar contraseña", "Actualizar contraseña de la cuenta con Polkit", ("contrasena", "password", "clave", "sesion", "login", "greetd")),
    SearchItem("dt.time", "datetime", "Fecha, hora y zona horaria", "Sincronización NTP y zona horaria", ("fecha", "hora", "zona horaria", "ntp", "reloj", "timezone")),
    SearchItem("dt.locale", "datetime", "Idioma y región", "Configurar idioma del sistema y teclado", ("idioma", "region", "locale", "espanol", "latam", "language")),
    SearchItem("game.gpu", "gaming", "Configurar GPU", "Detección Intel, AMD y NVIDIA (gpu-run / prime-run)", ("gpu", "grafica", "nvidia", "amd", "intel", "prime-run", "gpu-run", "vulkan")),
    SearchItem("game.stack", "gaming", "Steam, Proton y rendimiento", "Estado de Steam, GameMode, MangoHud y mandos", ("gaming", "juegos", "steam", "proton", "gamemode", "mangohud", "fps")),
    SearchItem("a11y.main", "accessibility", "Accesibilidad", "Tamaño de texto, alto contraste, lector y lupa", ("accesibilidad", "texto", "contraste", "lector", "lupa", "orca", "puntero")),
    SearchItem("sec.firewall", "security", "Firewall y privacidad", "Estado del cortafuegos, cámara, micrófono y SSH", ("seguridad", "privacidad", "firewall", "cortafuegos", "camara", "microfono", "ssh", "certificados")),
    SearchItem("sec.audit", "security", "Auditoría y permisos", "Registro administrativo de Polkit y usuarios privilegiados", ("auditoria", "log", "polkit", "pkexec", "privilegiados")),
    SearchItem("upd.bootc", "updates", "Actualizar Otelax OS", "Estado bootc, actualización, canal stable/testing y rollback", ("actualizar", "actualizaciones", "bootc", "upgrade", "rollback", "stable", "testing", "canal", "despliegues", "antigravity")),
    SearchItem("adv.services", "advanced", "Servicios y procesos", "Unidades systemd, CPU, RAM y visor de logs", ("avanzadas", "servicios", "systemd", "procesos", "hardware", "kernel", "logs", "journalctl", "terminal", "desarrollador")),
)


def _normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.strip().lower())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


_STOP_WORDS = frozenset({"cambiar", "activar", "desactivar", "configurar", "ver", "abrir", "mi", "el", "la", "de", "en", "y"})


def search_settings(query: str, items: Tuple[SearchItem, ...] = SEARCH_ITEMS) -> List[SearchItem]:
    """Accent- and case-insensitive ranked search over settings items and synonyms."""
    q = _normalize(query)
    if not q:
        return list(items)

    raw_tokens = [tok for tok in q.split() if tok]
    tokens = [tok for tok in raw_tokens if tok not in _STOP_WORDS] or raw_tokens
    scored: List[Tuple[int, SearchItem]] = []
    for item in items:
        title_n = _normalize(item.title)
        sub_n = _normalize(item.subtitle)
        kw_n = [_normalize(k) for k in item.keywords]
        haystack = " ".join([title_n, sub_n, *kw_n])
        if not all(tok in haystack for tok in tokens):
            continue
        score = 0
        if q in title_n:
            score += 10
        if any(q == k for k in kw_n):
            score += 8
        elif any(q in k for k in kw_n):
            score += 5
        if any(tok in title_n for tok in tokens):
            score += 4
        if any(tok == k for tok in tokens for k in kw_n):
            score += 4
        if q in sub_n:
            score += 3
        scored.append((score, item))

    scored.sort(key=lambda pair: (-pair[0], pair[1].title.lower()))
    return [pair[1] for pair in scored]

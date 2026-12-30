#!/usr/bin/env python3
"""Otelax Voz - Floating Spanish voice & command assistant (GTK4 + gtk4-layer-shell)."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from typing import Optional

LIB_DIR = Path(__file__).resolve().parent
if str(LIB_DIR) not in sys.path:
    sys.path.insert(0, str(LIB_DIR))

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Gdk, GLib, Gtk, Gtk4LayerShell as LayerShell  # noqa: E402

import assistant  # noqa: E402

VOICE_CSS = b"""
window.otelax-voice-window {
    background: transparent;
}
box.otelax-voice-card {
    background: rgba(20, 23, 31, 0.95);
    border: 1px solid rgba(51, 204, 255, 0.45);
    border-radius: 18px;
    padding: 18px 20px;
}
.otelax-voice-title {
    font-size: 16px;
    font-weight: 700;
    color: #33ccff;
}
.otelax-voice-reply {
    font-size: 13.5px;
    color: #e6ecf5;
    background: rgba(255, 255, 255, 0.05);
    border-radius: 10px;
    padding: 10px 12px;
}
button.otelax-mic-btn {
    background: #33ccff;
    color: #14171f;
    font-weight: 700;
    border-radius: 10px;
    padding: 9px 16px;
}
"""


def _spawn(command: list[str]) -> None:
    try:
        subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError as exc:
        print(f"otelax-voice: failed to execute {command[0]!r}: {exc}", file=sys.stderr)


class VoiceWindow(Gtk.ApplicationWindow):
    def __init__(self, app: Gtk.Application) -> None:
        super().__init__(application=app, title="Otelax Voz")
        self.add_css_class("otelax-voice-window")
        self.set_decorated(False)
        self.set_resizable(False)

        LayerShell.init_for_window(self)
        LayerShell.set_namespace(self, "otelax-voice")
        LayerShell.set_layer(self, LayerShell.Layer.OVERLAY)
        LayerShell.set_anchor(self, LayerShell.Edge.BOTTOM, True)
        LayerShell.set_margin(self, LayerShell.Edge.BOTTOM, 76)
        LayerShell.set_keyboard_mode(self, LayerShell.KeyboardMode.EXCLUSIVE)

        key_ctrl = Gtk.EventControllerKey()
        key_ctrl.connect("key-pressed", self._on_key_pressed)
        self.add_controller(key_ctrl)

        self._pending_cmd: Optional[tuple[str, ...]] = None
        self._tts_enabled = True

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        card.add_css_class("otelax-voice-card")
        card.set_size_request(520, -1)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        title = Gtk.Label(label="Otelax Voz", xalign=0, hexpand=True, use_markup=False)
        title.add_css_class("otelax-voice-title")
        tts_toggle = Gtk.CheckButton(label="Leer en voz alta")
        tts_toggle.set_active(True)
        tts_toggle.connect("toggled", lambda b: setattr(self, "_tts_enabled", bool(b.get_active())))
        close_btn = Gtk.Button(label="Cerrar")
        close_btn.connect("clicked", lambda _b: self._close_all())
        header.append(title)
        header.append(tts_toggle)
        header.append(close_btn)
        card.append(header)

        self._reply_label = Gtk.Label(
            label="Hola, ¿qué aplicación necesitas abrir o qué puedo hacer por ti?",
            xalign=0,
            wrap=True,
            use_markup=False,
        )
        self._reply_label.add_css_class("otelax-voice-reply")
        card.append(self._reply_label)

        self._confirm_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self._confirm_box.set_visible(False)
        confirm_btn = Gtk.Button(label="Confirmar")
        confirm_btn.add_css_class("destructive-action")
        confirm_btn.connect("clicked", self._on_confirm_pending)
        cancel_btn = Gtk.Button(label="Cancelar")
        cancel_btn.connect("clicked", self._on_cancel_pending)
        self._confirm_box.append(confirm_btn)
        self._confirm_box.append(cancel_btn)
        card.append(self._confirm_box)

        input_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self._entry = Gtk.Entry(
            placeholder_text="Escribe o dicta: 'abre Firefox', 'sube el volumen'…",
            hexpand=True,
        )
        self._entry.connect("activate", self._on_submit_text)
        send_btn = Gtk.Button(label="Enviar")
        send_btn.connect("clicked", self._on_submit_text)
        self._mic_btn = Gtk.Button(label="Hablar (5 s)")
        self._mic_btn.add_css_class("otelax-mic-btn")
        self._mic_btn.connect("clicked", self._on_record_clicked)
        input_row.append(self._entry)
        input_row.append(send_btn)
        input_row.append(self._mic_btn)
        card.append(input_row)

        self.set_child(card)

    def focus_entry(self) -> None:
        self._entry.grab_focus()

    def _close_all(self) -> None:
        app = self.get_application()
        self.close()
        if app is not None:
            app.quit()

    def _speak(self, text: str) -> None:
        if not self._tts_enabled:
            return
        cmd = assistant.build_tts_command(text)

        def worker() -> None:
            try:
                subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20, check=False)
            except (OSError, subprocess.SubprocessError):
                pass

        threading.Thread(target=worker, daemon=True).start()

    def _handle_text(self, text: str) -> None:
        intent = assistant.parse_intent(text)
        self._reply_label.set_text(intent.reply)
        self._speak(intent.reply)

        if intent.requires_confirmation and intent.command:
            self._pending_cmd = intent.command
            self._confirm_box.set_visible(True)
            return

        self._pending_cmd = None
        self._confirm_box.set_visible(False)
        if intent.command:
            _spawn(list(intent.command))

    def _on_submit_text(self, _widget: Gtk.Widget) -> None:
        text = self._entry.get_text().strip()
        self._entry.set_text("")
        if text:
            self._handle_text(text)

    def _on_confirm_pending(self, _btn: Gtk.Button) -> None:
        cmd = self._pending_cmd
        self._pending_cmd = None
        self._confirm_box.set_visible(False)
        if cmd:
            _spawn(list(cmd))
        self._close_all()

    def _on_cancel_pending(self, _btn: Gtk.Button) -> None:
        self._pending_cmd = None
        self._confirm_box.set_visible(False)
        self._reply_label.set_text("Acción cancelada. ¿Necesitas algo más?")

    def _on_record_clicked(self, _btn: Gtk.Button) -> None:
        self._mic_btn.set_sensitive(False)
        self._reply_label.set_text("Escuchando tu micrófono (5 segundos)…")

        def worker() -> None:
            with tempfile.TemporaryDirectory() as tmp:
                wav = Path(tmp) / "voice.wav"
                rec_cmd = assistant.build_record_command(wav, seconds=5)
                try:
                    proc = subprocess.run(rec_cmd, capture_output=True, text=True, timeout=15, check=False)
                except (OSError, subprocess.SubprocessError) as exc:
                    GLib.idle_add(self._on_record_done, False, f"Error al grabar audio: {exc}")
                    return
                if proc.returncode not in (0, 124) or not wav.exists():
                    GLib.idle_add(self._on_record_done, False, "No se pudo grabar desde el micrófono (PipeWire).")
                    return
                ok, result = assistant.transcribe_wav(wav)
                GLib.idle_add(self._on_record_done, ok, result)

        threading.Thread(target=worker, daemon=True).start()

    def _on_record_done(self, ok: bool, text: str) -> bool:
        self._mic_btn.set_sensitive(True)
        if not ok:
            self._reply_label.set_text(text)
            self._speak(text)
            return False
        self._entry.set_text(text)
        self._handle_text(text)
        return False

    def _on_key_pressed(
        self,
        _ctrl: Gtk.EventControllerKey,
        keyval: int,
        _keycode: int,
        _state: Gdk.ModifierType,
    ) -> bool:
        if keyval == Gdk.KEY_Escape:
            self._close_all()
            return True
        return False


class VoiceApp(Gtk.Application):
    def __init__(self) -> None:
        super().__init__(application_id="online.grupooh.Otelax.Voice")
        self._window: Optional[VoiceWindow] = None

    def do_startup(self) -> None:
        Gtk.Application.do_startup(self)
        settings = Gtk.Settings.get_default()
        if settings is not None:
            settings.set_property("gtk-application-prefer-dark-theme", True)
        provider = Gtk.CssProvider()
        provider.load_from_data(VOICE_CSS)
        display = Gdk.Display.get_default()
        if display is not None:
            Gtk.StyleContext.add_provider_for_display(
                display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )

    def do_activate(self) -> None:
        if self._window is not None:
            self._window.close()
            self._window = None
            self.quit()
            return
        self._window = VoiceWindow(self)
        self._window.present()
        self._window.focus_entry()


def main() -> int:
    app = VoiceApp()
    return app.run(None)


if __name__ == "__main__":
    raise SystemExit(main())

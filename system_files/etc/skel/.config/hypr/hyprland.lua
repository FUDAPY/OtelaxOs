-- Otelax OS - Default Hyprland configuration (Wayland-only, low-RAM, Hyprland 0.57.2 Lua)

-- Monitor
hl.monitor({
    output   = "",
    mode     = "preferred",
    position = "auto",
    scale    = "1",
})

-- Wayland environment variables
hl.env("XDG_CURRENT_DESKTOP", "Hyprland")
hl.env("XDG_SESSION_TYPE", "wayland")
hl.env("XDG_SESSION_DESKTOP", "Hyprland")
hl.env("GDK_BACKEND", "wayland,x11,*")
hl.env("QT_QPA_PLATFORM", "wayland;xcb")
hl.env("SDL_VIDEODRIVER", "wayland")
hl.env("CLUTTER_BACKEND", "wayland")
hl.env("MOZ_ENABLE_WAYLAND", "1")
hl.env("ELECTRON_OZONE_PLATFORM_HINT", "wayland")
hl.env("XCURSOR_SIZE", "24")

-- Autostart lightweight Wayland services
hl.on("hyprland.start", function()
    hl.exec_cmd("dbus-update-activation-environment --systemd WAYLAND_DISPLAY XDG_CURRENT_DESKTOP")
    hl.exec_cmd("xdg-user-dirs-update")
    hl.exec_cmd("/usr/libexec/hyprpolkitagent")
    hl.exec_cmd("waybar")
    hl.exec_cmd("mako")
    hl.exec_cmd("sh -c 'command -v pcmanfm-qt >/dev/null 2>&1 && exec pcmanfm-qt --desktop || exec hyprpaper'")
    hl.exec_cmd("otelax-desktop-clock")
    hl.exec_cmd("otelax-dock")
    hl.exec_cmd("otelax-apply-appearance")
    hl.exec_cmd("hypridle")
    hl.exec_cmd([[sh -c 'sleep 2 && command -v notify-send >/dev/null 2>&1 && notify-send "Otelax OS 45" "Escritorio Hyprland Wayland listo"']])
end)

-- Core programs
local terminal    = "foot"
local fileManager = "thunar"
local menu        = "otelax-menu"
local editor      = "codium"

-- Compositor options
hl.config({
    general = {
        gaps_in     = 4,
        gaps_out    = 8,
        border_size = 2,
        col = {
            active_border   = { colors = { "rgba(33ccffee)", "rgba(00ff99ee)" }, angle = 45 },
            inactive_border = "rgba(44475aaa)",
        },
        layout        = "dwindle",
        allow_tearing = false,
    },

    decoration = {
        rounding = 6,
        blur = {
            enabled = false,
        },
        shadow = {
            enabled = false,
        },
    },

    animations = {
        enabled = true,
    },

    dwindle = {
        preserve_split = true,
    },

    misc = {
        force_default_wallpaper  = 0,
        disable_hyprland_logo    = true,
        disable_splash_rendering = true,
    },

    debug = {
        vfr = true,
    },

    input = {
        kb_layout    = "latam",
        follow_mouse = 1,
        sensitivity  = 0,
        touchpad = {
            natural_scroll = true,
        },
    },
})

-- Animations
hl.curve("fast", { type = "bezier", points = { { 0.2, 0.9 }, { 0.2, 1.0 } } })
hl.animation({ leaf = "windows",    enabled = true, speed = 3, bezier = "fast" })
hl.animation({ leaf = "fade",       enabled = true, speed = 3, bezier = "fast" })
hl.animation({ leaf = "workspaces", enabled = true, speed = 3, bezier = "fast" })

-- Keybindings
local mainMod = "SUPER"

-- Core keybindings (audited: zero duplicates)
hl.bind(mainMod .. " + Return",    hl.dsp.exec_cmd(terminal))
hl.bind("CTRL + ALT + T",          hl.dsp.exec_cmd(terminal))
hl.bind(mainMod .. " + I",         hl.dsp.exec_cmd("otelax-panel"))
hl.bind(mainMod .. " + A",         hl.dsp.exec_cmd("sh -c 'command -v otelax-quick-settings >/dev/null 2>&1 && exec otelax-quick-settings || exec otelax-panel'"))
hl.bind(mainMod .. " + SHIFT + A", hl.dsp.exec_cmd("otelax-voice"))
hl.bind(mainMod .. " + L",         hl.dsp.exec_cmd("hyprlock"))
hl.bind(mainMod .. " + D",         hl.dsp.exec_cmd("hyprctl dispatch togglespecialworkspace desktop"))
hl.bind(mainMod .. " + space",     hl.dsp.exec_cmd(menu))
hl.bind(mainMod .. " + S",         hl.dsp.exec_cmd("fuzzel"))
hl.bind(mainMod .. " + E",         hl.dsp.exec_cmd(fileManager))
hl.bind(mainMod .. " + C",         hl.dsp.exec_cmd(editor))
hl.bind(mainMod .. " + Q",         hl.dsp.window.close())
hl.bind(mainMod .. " + SHIFT + E", hl.dsp.exit())
hl.bind(mainMod .. " + V",         hl.dsp.window.float({ action = "toggle" }))
hl.bind(mainMod .. " + F",         hl.dsp.window.fullscreen({ mode = "fullscreen", action = "toggle" }))
hl.bind(mainMod .. " + M",         hl.dsp.exec_cmd("hyprctl dispatch movetoworkspacesilent special:minimized"))
hl.bind(mainMod .. " + SHIFT + M", hl.dsp.exec_cmd("hyprctl dispatch togglespecialworkspace minimized"))
hl.bind(mainMod .. " + Escape",    hl.dsp.exec_cmd("hyprlock"))
hl.bind("ALT + Tab",               hl.dsp.exec_cmd("hyprctl dispatch cyclenext"))

-- Screenshots (grim + slurp + wl-clipboard)
hl.bind("Print",         hl.dsp.exec_cmd('grim -g "$(slurp)" - | wl-copy'))
hl.bind("SHIFT + Print", hl.dsp.exec_cmd("grim - | wl-copy"))

-- Window focus (SUPER + L reserved for session lock)
hl.bind(mainMod .. " + left",  hl.dsp.focus({ direction = "left" }))
hl.bind(mainMod .. " + right", hl.dsp.focus({ direction = "right" }))
hl.bind(mainMod .. " + up",    hl.dsp.focus({ direction = "up" }))
hl.bind(mainMod .. " + down",  hl.dsp.focus({ direction = "down" }))
hl.bind(mainMod .. " + h",     hl.dsp.focus({ direction = "left" }))
hl.bind(mainMod .. " + k",     hl.dsp.focus({ direction = "up" }))
hl.bind(mainMod .. " + j",     hl.dsp.focus({ direction = "down" }))

-- Workspaces 1-9
for i = 1, 9 do
    hl.bind(mainMod .. " + " .. i,         hl.dsp.focus({ workspace = i }))
    hl.bind(mainMod .. " + SHIFT + " .. i, hl.dsp.window.move({ workspace = i }))
end

-- Volume and brightness controls
hl.bind("XF86AudioRaiseVolume",  hl.dsp.exec_cmd("wpctl set-volume -l 1.5 @DEFAULT_AUDIO_SINK@ 5%+"), { locked = true, repeating = true })
hl.bind("XF86AudioLowerVolume",  hl.dsp.exec_cmd("wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-"),        { locked = true, repeating = true })
hl.bind("XF86AudioMute",         hl.dsp.exec_cmd("wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle"),       { locked = true })
hl.bind("XF86MonBrightnessUp",   hl.dsp.exec_cmd("brightnessctl set +5%"),                            { locked = true, repeating = true })
hl.bind("XF86MonBrightnessDown", hl.dsp.exec_cmd("brightnessctl set 5%-"),                            { locked = true, repeating = true })

-- Mouse bindings
hl.bind(mainMod .. " + mouse:272", hl.dsp.window.drag(),   { mouse = true })
hl.bind(mainMod .. " + mouse:273", hl.dsp.window.resize(), { mouse = true })

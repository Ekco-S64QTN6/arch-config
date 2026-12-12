#!/usr/bin/env bash
# Kaia desktop: the KAIA Plasma widgets, the cava overlay, the bot, KAIA // OPS
# and the irssi terminal as user services, the Kaia colour scheme and the
# drop-down terminal.
# Safe to run again: it updates what is installed.
#
#   ./install.sh            build and install everything
#   ./install.sh build      only assemble the widgets into the build folder
#   ./install.sh widgets    build and install only the widgets (then restart
#                           plasmashell to load them); services are left alone
#   ./install.sh overlay    reinstall the overlay and its KWin rule, restart it
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
KAIACORD="${KAIACORD:-$HOME/github/Kaiacord}"
BUILD="${XDG_CACHE_HOME:-$HOME/.cache}/kaia-desktop/build"
SHARE="${XDG_DATA_HOME:-$HOME/.local/share}/kaia-desktop"
UNITS="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
PORTRAIT="$HERE/portrait"                      # her face (KaiaBooth portrait t2), rigged
CODEC_JS="$KAIACORD/assets/kaia-avatar/js"      # the booth's animator, renderer and shaders

say() { printf '\033[38;2;61;255;138m::\033[0m %s\n' "$*"; }

build() {
    rm -rf "$BUILD"
    mkdir -p "$BUILD"
    for p in "$HERE"/plasmoids/*/; do
        id="$(basename "$p")"
        cp -r "$p" "$BUILD/$id"
        cp "$HERE"/common/* "$BUILD/$id/contents/ui/"
        # Configure → Look: the widget's glass.
        mkdir -p "$BUILD/$id/contents/config"
        cp "$HERE"/config/main.xml "$HERE"/config/config.qml "$BUILD/$id/contents/config/"
        cp "$HERE"/config/ConfigLook.qml "$BUILD/$id/contents/ui/"
    done
    mkdir -p "$BUILD/org.kaia.core/contents/images" "$BUILD/org.kaia.core/contents/codec"
    cp "$PORTRAIT/kaia_codec.webp" "$BUILD/org.kaia.core/contents/images/kaia_codec.webp"
    cp "$HERE"/codec/* "$BUILD/org.kaia.core/contents/codec/"
    for f in kaia-shaders kaia-animator kaia-renderer kaia-codec; do
        cp "$CODEC_JS/$f.js" "$BUILD/org.kaia.core/contents/codec/"
    done
    python3 - "$PORTRAIT" "$BUILD/org.kaia.core/contents/codec/portrait.js" <<'PY'
import base64, json, pathlib, sys
d, out = pathlib.Path(sys.argv[1]), sys.argv[2]
img = base64.b64encode((d / "kaia_codec.webp").read_bytes()).decode()
rig = json.loads((d / "kaia_rig.json").read_text())
pathlib.Path(out).write_text("window.KAIA_PORTRAIT = " + json.dumps(
    {"image": "data:image/webp;base64," + img, "rig": rig}, separators=(",", ":")) + ";\n")
PY
    say "widgets assembled in $BUILD"
}

install_widgets() {
    for d in "$BUILD"/*/; do
        id="$(basename "$d")"
        if kpackagetool6 -t Plasma/Applet -s "$id" >/dev/null 2>&1; then
            kpackagetool6 -t Plasma/Applet -u "$d" >/dev/null
        else
            kpackagetool6 -t Plasma/Applet -i "$d" >/dev/null
        fi
        say "widget $id"
    done
}

install_overlay() {
    mkdir -p "$SHARE"
    if [[ ! -x "$SHARE/venv/bin/python" ]]; then
        python3 -m venv "$SHARE/venv"
        "$SHARE/venv/bin/pip" install -q "PySide6-Essentials>=6.8"
    fi
    install -m 0644 "$HERE/overlay/kaia-cava.py" "$SHARE/kaia-cava.py"
    install -m 0644 "$HERE/overlay/cava.conf" "$SHARE/cava.conf"
    [[ -f "$SHARE/overlay.conf" ]] || install -m 0644 "$HERE/overlay/overlay.conf" "$SHARE/overlay.conf"
    say "cava overlay in $SHARE"
}

# The KWin rule that keeps the overlay above every window, on every desktop,
# along the bottom of the monitor overlay.conf names (else the primary), at the
# height it asks for.
install_kwin_rule() {
    local h want out geo x y w lift
    h="$(sed -n 's/^height *= *\([0-9]*\).*/\1/p' "$SHARE/overlay.conf" | head -1)"
    h="${h:-150}"
    # The monitor named by `output` in overlay.conf, or KDE's primary.
    want="$(sed -n 's/^output *= *\([^ ;]*\).*/\1/p' "$SHARE/overlay.conf" | head -1)"
    out="$(kscreen-doctor -o 2>/dev/null | sed 's/\x1b\[[0-9;]*m//g' | awk -v want="$want" '
        /^Output:/{name=$3} /priority 1$/{p=name} /Geometry:/{g[name]=$2" "$3}
        END{if (want != "" && (want in g)) p=want; print p; print g[p]}')"
    geo="$(echo "$out" | sed -n 2p)"
    x="${geo%%,*}"; y="${geo#*,}"; y="${y%% *}"; w="${geo##* }"; w="${w%%x*}"
    local hh="${geo##*x}"
    # Sit on top of a panel along that monitor's bottom edge, not over it: a
    # panel that dodges windows would hide for good under the bars. A floating
    # panel's window is its height plus 8 px above and below.
    lift="$(qdbus6 org.kde.plasmashell /PlasmaShell org.kde.PlasmaShell.evaluateScript "
        var lift = 0, ps = panels();
        for (var i = 0; i < ps.length; i++) {
            var g = screenGeometry(ps[i].screen);
            if (ps[i].location === 'bottom' && g.x === $x && g.y === $y)
                lift = Math.max(lift, ps[i].height + (ps[i].floating ? 16 : 0));
        }
        print(lift)" 2>/dev/null | tr -dc 0-9)"
    lift="${lift:-0}"
    y=$((y - lift))
    local g="kaia-cava"
    local kw=(kwriteconfig6 --file kwinrulesrc --group "$g")
    "${kw[@]}" --key Description "Kaia cava overlay: click-through bars along the bottom of the main monitor"
    "${kw[@]}" --key wmclass kaia-cava
    "${kw[@]}" --key wmclassmatch 1
    "${kw[@]}" --key types 1
    "${kw[@]}" --key above true;            "${kw[@]}" --key aboverule 2
    "${kw[@]}" --key position "$x,$((y + hh - h))"; "${kw[@]}" --key positionrule 2
    "${kw[@]}" --key size "$w,$h";          "${kw[@]}" --key sizerule 2
    "${kw[@]}" --key decorationpolicy none; "${kw[@]}" --key decorationpolicyrule 2
    "${kw[@]}" --key skiptaskbar true;      "${kw[@]}" --key skiptaskbarrule 2
    "${kw[@]}" --key skippager true;        "${kw[@]}" --key skippagerrule 2
    "${kw[@]}" --key skipswitcher true;     "${kw[@]}" --key skipswitcherrule 2
    "${kw[@]}" --key acceptfocus false;     "${kw[@]}" --key acceptfocusrule 2
    "${kw[@]}" --key desktops "";           "${kw[@]}" --key desktopsrule 2
    local order
    order="$(kreadconfig6 --file kwinrulesrc --group General --key Order)"
    case ",$order," in
        *",$g,"*) ;;
        *) kwriteconfig6 --file kwinrulesrc --group General --key Order "${order:+$order,}$g" ;;
    esac
    qdbus6 org.kde.KWin /KWin reconfigure >/dev/null 2>&1 || true
    say "KWin rule: overlay on $(echo "$out" | head -1) at $x,$((y + hh - h)) size ${w}x$h"
}

# New kitty and Dolphin windows open between the left monitor's two widget
# columns, level with their tops and feet (layout.js), with no titlebar and
# frame: the KWin rules kaia-terminal and kaia-files. They come last in the
# rules' order, so the title-matched kitty rules keep their windows.
gap_rule() {
    local g="$1" class="$2" what="$3"
    local kw=(kwriteconfig6 --file kwinrulesrc --group "$g")
    "${kw[@]}" --key Description "$what - between the KAIA widget columns, level with their tops, no titlebar (left monitor)"
    "${kw[@]}" --key wmclass "$class"; "${kw[@]}" --key wmclassmatch 1
    "${kw[@]}" --key types 1
    "${kw[@]}" --key position "544,16"; "${kw[@]}" --key positionrule 3
    "${kw[@]}" --key size "784,1008";   "${kw[@]}" --key sizerule 3
    "${kw[@]}" --key decorationpolicy none; "${kw[@]}" --key decorationpolicyrule 3
    local order
    order="$(kreadconfig6 --file kwinrulesrc --group General --key Order)"
    case ",$order," in
        *",$g,"*) ;;
        *) kwriteconfig6 --file kwinrulesrc --group General --key Order "${order:+$order,}$g" ;;
    esac
}

install_gap_rules() {
    gap_rule kaia-terminal kitty "Kitty"
    gap_rule kaia-files org.kde.dolphin "Dolphin"
    gap_rule kaia-drop kaia-drop "Drop-down terminal (kaia-drop)"
    qdbus6 org.kde.KWin /KWin reconfigure >/dev/null 2>&1 || true
    say "KWin rules: new kitty, Dolphin and drop-down windows at 544,16 size 784x1008 on the left monitor, no titlebar"
}

# The KAIA wallpaper (the picture, and cava's bars along the foot, behind the
# widgets) and the KWin script that brings the cava overlay up only over a
# window that fills its monitor (a game).
install_cava_desktop() {
    local id="org.kaia.wallpaper" d="$HERE/wallpaper/org.kaia.wallpaper"
    if kpackagetool6 -t Plasma/Wallpaper -s "$id" >/dev/null 2>&1; then
        kpackagetool6 -t Plasma/Wallpaper -u "$d" >/dev/null
    else
        kpackagetool6 -t Plasma/Wallpaper -i "$d" >/dev/null
    fi
    id="kaia-cava-mode" d="$HERE/kwin/kaia-cava-mode"
    if kpackagetool6 -t KWin/Script -s "$id" >/dev/null 2>&1; then
        kpackagetool6 -t KWin/Script -u "$d" >/dev/null
    else
        kpackagetool6 -t KWin/Script -i "$d" >/dev/null
    fi
    kwriteconfig6 --file kwinrc --group Plugins --key kaia-cava-modeEnabled true
    # Reload it, so an update takes.
    qdbus6 org.kde.KWin /Scripting org.kde.kwin.Scripting.unloadScript "$id" >/dev/null 2>&1 || true
    qdbus6 org.kde.KWin /KWin reconfigure >/dev/null 2>&1 || true
    say "wallpaper org.kaia.wallpaper, KWin script $id (the overlay only over a window filling its monitor)"
}

# The KAIA wallpapers (wallpaper/draw.py: a flat colour behind the widgets,
# light art in the middle), drawn once into ~/Pictures/KAIA Wallpapers.
install_pictures() {
    local out="$HOME/Pictures/KAIA Wallpapers"
    if [ ! -f "$out/iris-left.png" ]; then
        "$KAIACORD/venv/bin/python3" "$HERE/wallpaper/draw.py" "$out" >/dev/null
    fi
    say "wallpapers in $out"
}

install_bin() {
    mkdir -p "$HOME/.local/bin"
    for f in "$HERE"/bin/*; do
        ln -sf "$f" "$HOME/.local/bin/$(basename "$f")"
    done
    say "commands: $(cd "$HERE/bin" && echo *)"
}

install_services() {
    mkdir -p "$UNITS"
    for f in "$HERE"/systemd/*.service; do
        install -m 0644 "$f" "$UNITS/$(basename "$f")"
    done
    systemctl --user daemon-reload
    systemctl --user enable kaia-ops.service kaia-cava.service kaia-irc.service kaia-gpu-watch.service >/dev/null 2>&1
    # An OPS already answering (started by hand) keeps the port; the service
    # takes over at the next login.
    if ! curl -s -m 2 http://127.0.0.1:47433/api/ping >/dev/null; then
        systemctl --user start kaia-ops.service
    fi
    systemctl --user restart kaia-cava.service kaia-gpu-watch.service
    # Started, never restarted: a restart would drop irssi off every network.
    systemctl --user start kaia-irc.service
    say "services: kaiacord (start with kaia-bot), kaia-ops, kaia-cava, kaia-irc, kaia-gpu-watch"
}

install_apps() {
    mkdir -p "$HOME/.local/share/applications"
    for f in "$HERE"/applications/*.desktop; do
        install -m 0644 "$f" "$HOME/.local/share/applications/$(basename "$f")"
    done
    # Meta+Return shows and hides the drop-down terminal: registered with the
    # global shortcut service (in KWin), which launches the .desktop file.
    local id=(4 kaia-drop.desktop _launch "Kaia Drop-down Terminal" "Kaia Drop-down Terminal")
    busctl --user call org.kde.kglobalaccel /kglobalaccel org.kde.KGlobalAccel doRegister as "${id[@]}"
    # Meta (0x10000000) + Return (0x01000004); flags: set it, don't autoload a saved one.
    busctl --user call org.kde.kglobalaccel /kglobalaccel org.kde.KGlobalAccel setShortcut asaiu \
        "${id[@]}" 1 $((0x10000000 | 0x01000004)) 6 >/dev/null
    say "drop-down terminal on Meta+Return"
    # mpv.desktop runs kaia-play: music with no window, videos in mpv's. Every
    # type it lists (m4a included) opens with it.
    kbuildsycoca6 >/dev/null 2>&1 || true
    xdg-mime default mpv.desktop $(sed -n 's/^MimeType=//p' "$HERE/applications/mpv.desktop" | tr ';' ' ') 2>/dev/null || true
    say "opening music: kaia-play (no window; NOW PLAYING)"
}

install_theme() {
    mkdir -p "$HOME/.local/share/color-schemes"
    install -m 0644 "$HERE/color-schemes/Kaia.colors" "$HOME/.local/share/color-schemes/Kaia.colors"
    mkdir -p "$HOME/.config/kitty"
    install -m 0644 "$HERE/kitty/quick-access-terminal.conf" "$HOME/.config/kitty/quick-access-terminal.conf"
    install -m 0644 "$HERE/kitty/kaia.conf" "$HOME/.config/kitty/kaia.conf"
    if [[ -d "$HOME/.irssi" ]]; then
        install -m 0644 "$HERE/irssi/kaia.theme" "$HOME/.irssi/kaia.theme"
    fi
    say "colour scheme Kaia, the drop-down terminal's config, irssi's kaia theme (/set theme kaia)"
}

case "${1:-all}" in
    build) build ;;
    widgets)
        build
        install_widgets
        say "now: systemctl --user restart plasma-plasmashell"
        ;;
    overlay) install_overlay; install_kwin_rule; install_cava_desktop; systemctl --user restart kaia-cava.service ;;
    pictures) install_pictures ;;
    all)
        build
        install_widgets
        install_overlay
        install_kwin_rule
        install_gap_rules
        install_cava_desktop
        install_pictures
        install_bin
        install_services
        install_apps
        install_theme
        say "done: now ./layout.sh puts the widgets on the desktop"
        ;;
    *) echo "usage: $0 [build|widgets|overlay|pictures|all]" >&2; exit 2 ;;
esac

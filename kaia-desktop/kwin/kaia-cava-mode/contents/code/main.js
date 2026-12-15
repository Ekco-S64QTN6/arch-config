// KAIA cava mode. kaia-cava's overlay (app id kaia-cava, kept above every
// window by its own rule) is shown only while a window fills the monitor it
// runs along: a game such as EverQuest, a fullscreen video. Otherwise it is
// minimised, and the KAIA wallpaper draws the same bars on the desktop, under
// the widgets and under every window.

var CAVA = "kaia-cava";
// The login intro covers both monitors with its own picture; no bars over it.
var INTRO = "kaia-intro";

function cavaWindow() {
    var ws = workspace.windowList();
    for (var i = 0; i < ws.length; i++)
        if (ws[i].resourceClass == CAVA) return ws[i];
    return null;
}

function onThisDesktop(w) {
    if (w.onAllDesktops) return true;
    var ds = w.desktops, cur = workspace.currentDesktop;
    for (var i = 0; i < ds.length; i++)
        if (ds[i].id == cur.id) return true;
    return false;
}

// A window that covers the whole of `out`.
function fills(w, out) {
    if (!w.normalWindow || w.minimized || w.resourceClass == CAVA || w.resourceClass == INTRO) return false;
    if (!w.output || w.output.name != out.name || !onThisDesktop(w)) return false;
    if (w.fullScreen) return true;
    var f = w.frameGeometry, g = out.geometry;
    return f.x <= g.x && f.y <= g.y && f.x + f.width >= g.x + g.width && f.y + f.height >= g.y + g.height;
}

function update() {
    var cava = cavaWindow();
    if (!cava || !cava.output) return;
    var up = false, ws = workspace.windowList();
    for (var i = 0; i < ws.length && !up; i++)
        if (fills(ws[i], cava.output)) up = true;
    if (cava.minimized == up) cava.minimized = !up;
}

function watch(w) {
    w.minimizedChanged.connect(update);
    w.frameGeometryChanged.connect(update);
    w.fullScreenChanged.connect(update);
    w.outputChanged.connect(update);
    w.desktopsChanged.connect(update);
}

var all = workspace.windowList();
for (var i = 0; i < all.length; i++) watch(all[i]);
workspace.windowAdded.connect(function (w) { watch(w); update(); });
workspace.windowRemoved.connect(update);
workspace.currentDesktopChanged.connect(update);
update();

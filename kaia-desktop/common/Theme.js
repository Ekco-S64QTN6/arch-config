.pragma library
// Astra • phosphor, oxidised copper and amber.

var bg      = "#02090a"
var panel   = Qt.rgba(0.018, 0.064, 0.067, 0.86)
// How much a panel hides the wallpaper behind it: 0 is clear, 1 is solid.
// glass for the left monitor's widgets, glassDense for the right's (more
// text, a brighter wallpaper). A widget's Configure → Look overrides either.
var glass     = 0.72
var glassDense= 0.81
var panel2  = Qt.rgba(0.032, 0.101, 0.104, 0.90)
var line    = "#20403e"
var cyan    = "#6ae5db"
var cyanSoft= "#81dbcc"
var green   = "#72f8af"
var yellow  = "#ffd595"
var orange  = "#ff9c52"
var red     = "#ff7167"
var pink    = "#ffad72"
var purple  = "#8abccf"
var text    = "#e1f7ef"
var mid     = "#a2c4be"
var dim     = "#80a5a0"
var faint   = "#264642"

var mono    = "Maple Mono NF"
var ops     = "http://127.0.0.1:47433"

// A reading's colour: its own hue until it runs hot.
function heat(pct, hue) {
    if (pct >= 90) return red
    if (pct >= 80) return orange
    return hue
}

function level(pct) {
    if (pct >= 85) return red
    if (pct >= 70) return orange
    if (pct >= 50) return yellow
    return green
}

function levelColor(lvl) {
    switch (lvl) {
    case "ERROR": case "CRITICAL": return red
    case "WARNING": return yellow
    case "SUCCESS": return green
    case "ACTION": return purple
    case "INFO": return cyanSoft
    default: return dim
    }
}

function bytes(b) {
    if (b === undefined || b === null || isNaN(b)) return "–"
    var u = ["B", "K", "M", "G", "T"], i = 0
    while (Math.abs(b) >= 1024 && i < u.length - 1) { b /= 1024; i++ }
    return (b >= 100 || i === 0 ? b.toFixed(0) : b.toFixed(1)) + u[i]
}

// A hex colour at some opacity.
function alpha(hex, a) {
    var h = String(hex).replace("#", "")
    return Qt.rgba(parseInt(h.substr(0, 2), 16) / 255, parseInt(h.substr(2, 2), 16) / 255,
                   parseInt(h.substr(4, 2), 16) / 255, a)
}

function rate(b) { return bytes(b) + "/s" }

function ago(ts, now) {
    var s = Math.max(0, Math.round(now - ts))
    if (s < 60) return s + "s ago"
    if (s < 3600) return Math.round(s / 60) + "m ago"
    if (s < 86400) return Math.round(s / 3600) + "h ago"
    return Math.round(s / 86400) + "d ago"
}

function span(s) {
    s = Math.max(0, Math.round(s))
    var d = Math.floor(s / 86400), h = Math.floor(s % 86400 / 3600), m = Math.floor(s % 3600 / 60), x = s % 60
    function p(n) { return n < 10 ? "0" + n : "" + n }
    return (d > 0 ? d + "d " : "") + p(h) + ":" + p(m) + ":" + p(x)
}

function clock(ts) {
    var d = new Date(ts * 1000)
    function p(n) { return n < 10 ? "0" + n : "" + n }
    return p(d.getHours()) + ":" + p(d.getMinutes()) + ":" + p(d.getSeconds())
}

// GET a KAIA // OPS endpoint as JSON; ok(data) or fail(status).
function get(path, ok, fail) {
    var x = new XMLHttpRequest()
    x.onreadystatechange = function () {
        if (x.readyState !== XMLHttpRequest.DONE) return
        if (x.status === 200) {
            var d = null
            try { d = JSON.parse(x.responseText) } catch (e) { if (fail) fail(-1); return }
            ok(d)
        } else if (fail) fail(x.status)
    }
    x.open("GET", ops + path)
    x.send()
}

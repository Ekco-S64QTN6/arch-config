import QtQuick
import QtWebEngine

// Kaia's animated codec: ../codec/index.html runs the booth's animator and
// renderer in a web view. CoreView loads this file through a Loader, so a
// machine without QtWebEngine shows her still portrait instead of an empty card.
WebEngineView {
    id: view
    url: Qt.resolvedUrl("../codec/index.html")
    backgroundColor: "black"
    enabled: false                  // CoreView handles taps without giving Chromium focus
    settings.localContentCanAccessFileUrls: true
    // kaia-cava's bars on ws://127.0.0.1:47434: she nods to the music.
    settings.localContentCanAccessRemoteUrls: true
    settings.showScrollBars: false

    property bool ready: false
    property var last: null

    function send(js) { if (ready) runJavaScript("window.desk && " + js) }
    function push(s) { last = s; send("desk.state(" + JSON.stringify(s) + ")") }
    function pointer(x, y, tap) {
        send("desk.pointer(" + JSON.stringify(x) + "," + JSON.stringify(y) + "," + (tap ? "true" : "false") + ")")
    }
    function speak(text) { send("desk.speak(" + JSON.stringify(text || "") + ")") }
    function react(kind) { send("desk.react(" + JSON.stringify(kind) + ")") }
    function event(kind, text) { send("desk.event(" + JSON.stringify(kind) + ", " + JSON.stringify(text || "") + ")") }

    onLoadingChanged: function (req) {
        ready = req.status === WebEngineView.LoadSucceededStatus
        if (ready && last) push(last)
    }
    // The page's own report (and any error) reaches plasmashell's journal.
    onJavaScriptConsoleMessage: function (level, message, line, source) {
        if (level === WebEngineView.InfoMessageLevel) console.info("KAIA // CORE codec:", message)
        else console.warn("KAIA // CORE codec:", message, "(" + source + ":" + line + ")")
    }
    // A crashed page comes back on its own.
    onRenderProcessTerminated: function () { ready = false; revive.start() }
    Timer { id: revive; interval: 5000; onTriggered: view.reload() }
}

import QtQuick
import QtQuick.Window
import "file:///home/ekco/.cache/kaia-desktop/build/org.kaia.irc/contents/ui" as Irc
import "file:///home/ekco/.cache/kaia-desktop/build/org.kaia.clock/contents/ui" as Clock
import "file:///home/ekco/.cache/kaia-desktop/build/org.kaia.systems/contents/ui" as Systems
import "file:///home/ekco/.cache/kaia-desktop/build/org.kaia.procs/contents/ui" as Procs

// The right monitor as the widgets will sit on it, rendered to a file (the
// irssi terminal itself isn't in it: it's a separate kitty).
Window {
    id: win
    width: 1920; height: 1080
    visible: true
    color: "black"
    title: "kaia-preview"

    property string wallpaper: Qt.application.arguments[Qt.application.arguments.length - 1]
    property string out: "/tmp/kaia-preview-right.png"

    Image { anchors.fill: parent; source: win.wallpaper; fillMode: Image.PreserveAspectCrop }

    Irc.IrcView         { x: 16;   y: 16;  width: 1312; height: 1040 }
    Clock.ClockView     { x: 1344; y: 16;  width: 560; height: 192 }
    Systems.SystemsView { x: 1344; y: 224; width: 560; height: 240 }
    Procs.ProcsView     { x: 1344; y: 480; width: 560; height: 576 }

    Timer {
        interval: 7000; running: true
        onTriggered: win.contentItem.grabToImage(function (r) { r.saveToFile(win.out); Qt.quit() })
    }
}

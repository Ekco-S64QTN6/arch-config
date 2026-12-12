import QtQuick
import QtQuick.Window
import "file:///home/ekco/.cache/kaia-desktop/build/org.kaia.core/contents/ui" as Core
import "file:///home/ekco/.cache/kaia-desktop/build/org.kaia.telemetry/contents/ui" as Tele
import "file:///home/ekco/.cache/kaia-desktop/build/org.kaia.chatter/contents/ui" as Chat
import "file:///home/ekco/.cache/kaia-desktop/build/org.kaia.media/contents/ui" as Media

// The left monitor as the widgets will sit on it, rendered to a file.
Window {
    id: win
    width: 1920; height: 1080
    visible: true
    color: "black"
    title: "kaia-preview"

    property string wallpaper: Qt.application.arguments[Qt.application.arguments.length - 1]
    property string out: "/tmp/kaia-preview.png"

    Image { anchors.fill: parent; source: win.wallpaper; fillMode: Image.PreserveAspectCrop }

    Core.CoreView      { x: 16;   y: 16;  width: 512; height: 1008 }
    Tele.TelemetryView { x: 1344; y: 16;  width: 560; height: 352 }
    Media.MediaView    { x: 1344; y: 384; width: 560; height: 256 }
    Chat.ChatterView   { x: 1344; y: 656; width: 560; height: 368 }

    Timer {
        interval: 9000; running: true
        onTriggered: win.contentItem.grabToImage(function (r) { r.saveToFile(win.out); Qt.quit() })
    }
}

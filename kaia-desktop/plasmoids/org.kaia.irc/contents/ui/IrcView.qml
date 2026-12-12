import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasma5support as P5Support
import "Theme.js" as T

// KAIA // IRC: the frame the irssi terminal (kaia-irc.service) sits in. The
// terminal is a borderless kitty on the layer above the desktop, placed over
// this frame's body; when it isn't running, the body says so and starts it.
Item {
    id: irc
    implicitWidth: 820
    implicitHeight: 1008
    property real glass: T.glassDense

    Exec { id: svc; command: "systemctl --user is-active kaia-irc.service"; json: false; interval: 5000 }
    readonly property bool up: svc.value === "active"

    KaiaPanel {
        glass: irc.glass
        anchors.fill: parent
        title: "KAIA // IRC"
        subtitle: "irssi · click in to type"
        accent: T.cyan

        header: Pill {
            label: ""
            value: irc.up ? "LIVE" : (svc.value || "…").toUpperCase()
            tint: irc.up ? T.green : T.red
            dot: true
            pulse: irc.up
        }

        Column {
            anchors.centerIn: parent
            visible: svc.value !== null && !irc.up
            spacing: 12
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: "IRSSI ISN'T RUNNING"
                color: T.mid
                font { family: T.mono; pixelSize: 16; letterSpacing: 3 }
            }
            Rectangle {
                anchors.horizontalCenter: parent.horizontalCenter
                width: 140; height: 30
                color: tap.pressed ? T.alpha(T.green, 0.25) : T.alpha(T.green, 0.08)
                border { width: 1; color: T.green }
                Text {
                    anchors.centerIn: parent
                    text: "▶ START"
                    color: T.green
                    font { family: T.mono; pixelSize: 13; letterSpacing: 1.5 }
                }
                TapHandler { id: tap; onTapped: shell.connectSource("systemctl --user start kaia-irc.service") }
            }
        }
    }

    P5Support.DataSource {
        id: shell
        engine: "executable"
        onNewData: function (source, data) { disconnectSource(source); svc.run() }
    }
}

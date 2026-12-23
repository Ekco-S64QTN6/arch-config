import QtQuick
import QtQuick.Layouts
import QtWebSockets
import org.kde.plasma.private.mpris as Mpris
import "Theme.js" as T

// NOW PLAYING: whatever plays media on this machine (MPRIS), the same player
// Plasma's own media controls follow, with its cover, progress and controls.
Item {
    id: media
    implicitWidth: 560
    implicitHeight: 256
    property real glass: T.glass

    Mpris.Mpris2Model { id: mpris }
    readonly property var player: mpris.currentPlayer
    readonly property bool has: !!player && (player.track || "") !== ""
    readonly property bool playing: has && player.playbackStatus === Mpris.PlaybackStatus.Playing

    // MPRIS sends the position only on a seek: ask for it while playing.
    Timer {
        interval: 1000; repeat: true; running: media.playing
        onTriggered: if (media.player) media.player.updatePosition()
    }

    function mmss(us) {
        if (!us || us < 0) return "0:00"
        var s = Math.floor(us / 1e6)
        return Math.floor(s / 60) + ":" + (s % 60 < 10 ? "0" : "") + (s % 60)
    }

    component Btn: Rectangle {
        property string glyph: ""
        property bool enabledBtn: true
        signal clicked()
        width: 40; height: 28
        color: hover.hovered ? T.alpha(T.pink, 0.18) : T.alpha(T.pink, 0.06)
        border { width: 1; color: enabledBtn ? T.alpha(T.pink, 0.8) : T.faint }
        opacity: enabledBtn ? 1 : 0.4
        Text {
            anchors.centerIn: parent
            text: parent.glyph
            color: T.pink
            font { family: T.mono; pixelSize: 15 }
        }
        HoverHandler { id: hover }
        TapHandler { enabled: parent.enabledBtn; onTapped: parent.clicked() }
    }

    KaiaPanel {
        glass: media.glass
        anchors.fill: parent
        channel: "04"
        title: "Playback"
        subtitle: media.has ? (media.player.identity || "") : ""
        accent: T.pink

        RowLayout {
            id: playing
            anchors.fill: parent
            spacing: 16
            visible: media.has
            // The cover is as tall as the panel lets it be.
            readonly property real cover: Math.max(96, Math.min(220, height))

            Rectangle {
                Layout.preferredWidth: playing.cover
                Layout.preferredHeight: playing.cover
                Layout.alignment: Qt.AlignVCenter
                color: T.alpha(T.purple, 0.15)
                border { width: 1; color: T.alpha(T.pink, 0.6) }
                Text {
                    anchors.centerIn: parent
                    visible: art.status !== Image.Ready
                    text: "♪"
                    color: T.pink
                    font { family: T.mono; pixelSize: 44 }
                }
                Image {
                    id: art
                    anchors { fill: parent; margins: 1 }
                    source: media.has ? (media.player.artUrl || "") : ""
                    fillMode: Image.PreserveAspectCrop
                    asynchronous: true
                    sourceSize { width: 440; height: 440 }
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                spacing: 3

                Text {
                    Layout.fillWidth: true
                    text: media.has ? media.player.track : ""
                    color: T.text
                    font { family: T.mono; pixelSize: 17; weight: Font.DemiBold }
                    elide: Text.ElideRight
                }
                Text {
                    Layout.fillWidth: true
                    text: media.has ? (media.player.artist || "") : ""
                    color: T.cyanSoft
                    font { family: T.mono; pixelSize: 13 }
                    elide: Text.ElideRight
                }
                Text {
                    Layout.fillWidth: true
                    text: media.has ? (media.player.album || "") : ""
                    color: T.dim
                    font { family: T.mono; pixelSize: 11 }
                    elide: Text.ElideRight
                }
                Item { Layout.fillHeight: true }

                // Progress.
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    visible: media.has && media.player.length > 0
                    Rectangle {
                        Layout.fillWidth: true
                        height: 4
                        color: T.alpha(T.pink, 0.15)
                        Rectangle {
                            height: parent.height
                            width: media.has && media.player.length > 0
                                   ? parent.width * Math.min(1, media.player.position / media.player.length) : 0
                            color: T.pink
                        }
                    }
                    Text {
                        text: media.has ? media.mmss(media.player.position) + " / " + media.mmss(media.player.length) : ""
                        color: T.mid
                        font { family: T.mono; pixelSize: 11 }
                    }
                }

                Row {
                    spacing: 8
                    Btn { glyph: "⏮"; enabledBtn: media.has && media.player.canGoPrevious; onClicked: media.player.Previous() }
                    Btn { glyph: media.playing ? "⏸" : "▶"; enabledBtn: media.has && media.player.canControl
                          onClicked: media.player.PlayPause() }
                    Btn { glyph: "⏭"; enabledBtn: media.has && media.player.canGoNext; onClicked: media.player.Next() }
                    // Music plays with no window (kaia-play): this is how it stops.
                    Btn { glyph: "⏹"; enabledBtn: media.has && media.player.canStop; onClicked: media.player.Stop() }
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        leftPadding: 6
                        text: media.playing ? "▶ PLAYING" : "❚❚ PAUSED"
                        color: media.playing ? T.green : T.dim
                        font { family: T.mono; pixelSize: 11; letterSpacing: 1 }
                    }
                }
            }
        }

        // When MPRIS is silent, keep the sound from games, calls and browsers
        // visible. The existing Cava feed sends N levels followed by N peaks.
        Item {
            id: scope
            anchors.fill: parent
            visible: !media.has
            property var frame: []
            readonly property bool live: socket.status === WebSocket.Open
            WebSocket {
                id: socket
                url: "ws://127.0.0.1:47434"
                active: scope.visible && !retry.running
                onBinaryMessageReceived: function (message) {
                    scope.frame = new Uint8Array(message)
                }
                onStatusChanged: function (status) {
                    if (status === WebSocket.Error || status === WebSocket.Closed) {
                        scope.frame = []
                        if (scope.visible && !retry.running) retry.start()
                    }
                }
            }
            Timer { id: retry; interval: 5000 }
            Text {
                text: "SYSTEM AUDIO"
                font { family: T.mono; pixelSize: 11; letterSpacing: 1.5 }
                color: T.mid
            }
            Text {
                anchors.right: parent.right
                text: scope.live ? "CAVA" : "NO FEED"
                font { family: T.mono; pixelSize: 11; letterSpacing: 1.5 }
                color: scope.live ? T.green : T.dim
            }
            Item {
                anchors { fill: parent; topMargin: 26; bottomMargin: 25 }
                Repeater {
                    model: 5
                    Rectangle {
                        y: Math.round(index * (parent.height-1) / 4)
                        width: parent.width; height: 1; color: T.line; opacity: 0.45
                    }
                }
                Repeater {
                    model: 64
                    Item {
                        readonly property int n: Math.floor(scope.frame.length / 2)
                        readonly property int bin: Math.floor(index * n / 64)
                        x: index * parent.width / 64
                        width: parent.width / 64 - 2; height: parent.height
                        Rectangle {
                            width: parent.width
                            anchors.bottom: parent.bottom
                            height: parent.n ? Math.max(2, parent.height * scope.frame[parent.bin] / 255) : 2
                            color: T.cyanSoft
                        }
                        Rectangle {
                            width: parent.width; height: 2
                            visible: parent.n > 0 && scope.frame[parent.bin + parent.n] > 3
                            y: parent.n ? (parent.height - height) * (1 - scope.frame[parent.bin + parent.n] / 255) : 0
                            color: T.orange
                        }
                    }
                }
            }
            Row {
                anchors.bottom: parent.bottom
                Repeater {
                    model: ["BASS", "MID", "HIGH"]
                    Text {
                        width: scope.width / 3
                        horizontalAlignment: [Text.AlignLeft, Text.AlignHCenter, Text.AlignRight][index]
                        text: modelData; color: T.dim
                        font { family: T.mono; pixelSize: 10; letterSpacing: 1.2 }
                    }
                }
            }
        }
    }
}

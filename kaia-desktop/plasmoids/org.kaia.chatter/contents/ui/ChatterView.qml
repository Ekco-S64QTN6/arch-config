import QtQuick
import QtQuick.Layouts
import "Theme.js" as T

// SYSTEM CHATTER: her log as it is written, from KAIA // OPS.
Item {
    id: chat
    implicitWidth: 560
    implicitHeight: 380
    property real glass: T.glass

    property string minLevel: "INFO"      // DEBUG shows everything
    property int keep: 300
    property int lastSeq: 0
    property bool opsUp: false
    property bool follow: true

    ListModel { id: lines }

    function poll() {
        var q = "/api/logs?limit=" + (lastSeq ? 200 : 80) + (lastSeq ? "&after=" + lastSeq : "")
              + (minLevel !== "DEBUG" ? "&level=" + minLevel : "")
        T.get(q, function (d) {
            chat.opsUp = true
            var rows = d.lines || []
            for (var i = 0; i < rows.length; i++) {
                var r = rows[i]
                if (r[0] <= chat.lastSeq) continue
                lines.append({ seq: r[0], ts: r[1] || 0, level: r[2] || "", text: r[3] || "" })
            }
            if (d.seq) chat.lastSeq = Math.max(chat.lastSeq, d.seq)
            if (lines.count > chat.keep) lines.remove(0, lines.count - chat.keep)
            if (rows.length && chat.follow) view.positionViewAtEnd()
        }, function () { chat.opsUp = false })
    }

    function reset() { lines.clear(); lastSeq = 0; poll() }
    onMinLevelChanged: reset()

    Timer { interval: 1500; running: true; repeat: true; triggeredOnStart: true; onTriggered: chat.poll() }

    KaiaPanel {
        glass: chat.glass
        anchors.fill: parent
        channel: "05"
        title: "Event log"
        subtitle: chat.opsUp ? "logs/kaiacord.log" : "KAIA // OPS unreachable"
        accent: T.green

        header: [
            Text {
                text: chat.minLevel === "DEBUG" ? "ALL" : "INFO+"
                color: T.pink
                opacity: lvlMouse.containsMouse ? 1 : 0.7
                font { family: T.mono; pixelSize: 12; letterSpacing: 1 }
                MouseArea {
                    id: lvlMouse
                    anchors.fill: parent; anchors.margins: -6
                    hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                    onClicked: chat.minLevel = chat.minLevel === "DEBUG" ? "INFO" : "DEBUG"
                }
            }
        ]

        ListView {
            id: view
            anchors.fill: parent
            clip: true
            model: lines
            spacing: 3
            boundsBehavior: Flickable.StopAtBounds
            onMovementEnded: chat.follow = atYEnd
            onAtYEndChanged: if (atYEnd) chat.follow = true

            delegate: RowLayout {
                width: view.width
                spacing: 10
                Text {
                    Layout.alignment: Qt.AlignTop
                    text: T.clock(model.ts)
                    color: T.dim
                    font { family: T.mono; pixelSize: 12 }
                }
                Text {
                    Layout.alignment: Qt.AlignTop
                    Layout.preferredWidth: 66
                    text: model.level
                    color: T.levelColor(model.level)
                    font { family: T.mono; pixelSize: 12; letterSpacing: 0.5 }
                }
                Text {
                    Layout.fillWidth: true
                    text: model.text
                    color: model.level === "ERROR" || model.level === "CRITICAL" ? T.red
                         : model.level === "WARNING" ? T.yellow : model.level === "DEBUG" ? T.mid : T.text
                    wrapMode: Text.Wrap
                    maximumLineCount: 3
                    elide: Text.ElideRight
                    font { family: T.mono; pixelSize: 12 }
                }
            }
        }

        Text {
            anchors.centerIn: parent
            visible: lines.count === 0
            text: chat.opsUp ? "Waiting for events" : "Waiting for Kaia Ops"
            color: T.dim
            font { family: T.mono; pixelSize: 13; letterSpacing: 1 }
        }

        // Scrolled back: a way home.
        Rectangle {
            visible: !chat.follow
            anchors { right: parent.right; bottom: parent.bottom }
            width: 26; height: 26; radius: 13
            color: T.alpha(T.pink, 0.2)
            border { width: 1; color: T.pink }
            Text { anchors.centerIn: parent; text: "↓"; color: T.pink; font { family: T.mono; pixelSize: 13 } }
            MouseArea {
                anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                onClicked: { chat.follow = true; view.positionViewAtEnd() }
            }
        }
    }
}

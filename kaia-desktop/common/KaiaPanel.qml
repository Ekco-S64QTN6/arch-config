import QtQuick
import QtQuick.Shapes
import "Theme.js" as T

// A panel from her mockup: navy glass, a hairline border with chamfered
// corners, an uppercase title and the striped tab at the top right.
Item {
    id: panel
    property string title: ""
    property string subtitle: ""
    property color accent: T.cyanSoft
    property int cut: 12
    property real fillOpacity: 1.0
    // The glass (Theme.js): a little denser under the title than at the foot.
    property real glass: T.glass
    property real glassTop: Math.min(1, glass + 0.12)
    default property alias content: body.data
    property alias header: headerExtra.data

    Shape {
        anchors.fill: parent
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeWidth: 1
            strokeColor: Qt.rgba(panel.accent.r, panel.accent.g, panel.accent.b, 0.55)
            fillGradient: LinearGradient {
                x1: 0; y1: 0; x2: 0; y2: panel.height
                GradientStop { position: 0; color: Qt.rgba(T.panel.r, T.panel.g, T.panel.b, panel.glassTop * panel.fillOpacity) }
                GradientStop { position: Math.min(1, 60 / Math.max(1, panel.height)); color: Qt.rgba(T.panel.r, T.panel.g, T.panel.b, panel.glass * panel.fillOpacity) }
                GradientStop { position: 1; color: Qt.rgba(T.panel.r, T.panel.g, T.panel.b, panel.glass * panel.fillOpacity) }
            }
            startX: panel.cut; startY: 0.5
            PathLine { x: panel.width - 0.5; y: 0.5 }
            PathLine { x: panel.width - 0.5; y: panel.height - panel.cut }
            PathLine { x: panel.width - panel.cut; y: panel.height - 0.5 }
            PathLine { x: 0.5; y: panel.height - 0.5 }
            PathLine { x: 0.5; y: panel.cut }
            PathLine { x: panel.cut; y: 0.5 }
        }
        // Bright corner brackets.
        ShapePath {
            strokeWidth: 2
            strokeColor: panel.accent
            fillColor: "transparent"
            startX: 0.5; startY: panel.cut + 18
            PathLine { x: 0.5; y: panel.cut }
            PathLine { x: panel.cut; y: 0.5 }
            PathLine { x: panel.cut + 18; y: 0.5 }
        }
        ShapePath {
            strokeWidth: 2
            strokeColor: panel.accent
            fillColor: "transparent"
            startX: panel.width - 0.5; startY: panel.height - panel.cut - 18
            PathLine { x: panel.width - 0.5; y: panel.height - panel.cut }
            PathLine { x: panel.width - panel.cut; y: panel.height - 0.5 }
            PathLine { x: panel.width - panel.cut - 18; y: panel.height - 0.5 }
        }
    }

    Item {
        id: head
        visible: panel.title !== ""
        anchors { left: parent.left; right: parent.right; top: parent.top; leftMargin: 18; rightMargin: 14; topMargin: 8 }
        height: visible ? 30 : 0

        Text {
            id: titleText
            anchors { left: parent.left; verticalCenter: parent.verticalCenter }
            text: panel.title.toUpperCase()
            color: panel.accent
            font { family: T.mono; pixelSize: 15; weight: Font.DemiBold; letterSpacing: 1.6 }
        }
        // Stops short of the header's items and the stripes; a long one ends in "…".
        Text {
            anchors { left: titleText.right; leftMargin: 10; right: headerExtra.left; rightMargin: 12; baseline: titleText.baseline }
            text: panel.subtitle
            color: T.dim
            elide: Text.ElideRight
            font { family: T.mono; pixelSize: 11; letterSpacing: 0.8 }
        }
        Row {
            id: headerExtra
            anchors { right: stripes.left; rightMargin: 12; verticalCenter: parent.verticalCenter }
            spacing: 8
        }
        // The striped tab.
        Row {
            id: stripes
            anchors { right: parent.right; verticalCenter: parent.verticalCenter }
            spacing: 3
            Repeater {
                model: 3
                Rectangle {
                    width: index === 0 ? 26 : 10; height: 4
                    color: panel.accent
                    opacity: index === 0 ? 0.9 : 0.55
                    transform: Matrix4x4 { matrix: Qt.matrix4x4(1, -0.9, 0, 0,  0, 1, 0, 0,  0, 0, 1, 0,  0, 0, 0, 1) }
                }
            }
        }
        Rectangle {
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
            height: 1
            color: Qt.rgba(panel.accent.r, panel.accent.g, panel.accent.b, 0.22)
        }
    }

    Item {
        id: body
        anchors { left: parent.left; right: parent.right; top: head.bottom; bottom: parent.bottom
                  leftMargin: 16; rightMargin: 16; topMargin: 10; bottomMargin: 14 }
    }
}

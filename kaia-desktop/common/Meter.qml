import QtQuick
import "Theme.js" as T

// A segmented bar, like the signal bars in her mockup's telemetry table.
Item {
    id: meter
    property real value: 0          // 0..1
    property color tint: T.level(value * 100)
    property int segments: 16
    implicitHeight: 10

    Row {
        anchors.fill: parent
        spacing: 2
        Repeater {
            model: meter.segments
            Rectangle {
                width: (meter.width - (meter.segments - 1) * 2) / meter.segments
                height: meter.height
                radius: 0
                readonly property bool lit: (index + 0.5) / meter.segments <= meter.value
                color: lit ? meter.tint : T.faint
                opacity: lit ? 0.62 + 0.38 * (index + 1) / meter.segments : 0.55
                Behavior on color { ColorAnimation { duration: 250 } }
            }
        }
    }
}

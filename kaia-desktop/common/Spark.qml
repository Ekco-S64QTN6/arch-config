import QtQuick
import QtQuick.Shapes
import "Theme.js" as T

// A sparkline: the last `samples` readings of `value`, one every `interval`
// ms, as a line over a fill that fades to nothing. `ceiling` is the scale's top;
// 0 scales to the highest reading in view (for rates). `value2` draws a
// second line in `tint2` on the same scale (down and up, read and write).
Item {
    id: spark
    property real value: 0
    property real value2: NaN
    property real ceiling: 100
    property int samples: 90
    property int interval: 1000
    property color tint: T.cyan
    property color tint2: T.pink
    property real lineWidth: 1.4

    property var history: []
    property var history2: []
    readonly property bool two: !isNaN(value2)
    readonly property real range: {
        if (ceiling > 0) return ceiling
        var m = 1
        for (var i = 0; i < history.length; i++) m = Math.max(m, history[i])
        for (var j = 0; j < history2.length; j++) m = Math.max(m, history2[j])
        return m * 1.15
    }

    function push(h, v) {
        h = h.slice(Math.max(0, h.length - samples + 1))
        h.push(isNaN(v) || v === undefined || v === null ? 0 : v)
        return h
    }
    Timer {
        interval: spark.interval; running: true; repeat: true; triggeredOnStart: true
        onTriggered: {
            spark.history = spark.push(spark.history, spark.value)
            if (spark.two) spark.history2 = spark.push(spark.history2, spark.value2)
        }
    }

    // The newest reading sits at the right edge; older ones walk left.
    function line(h) {
        var pts = [], n = h.length
        if (n < 2) return pts
        var step = width / (samples - 1), lw = lineWidth
        for (var i = 0; i < n; i++)
            pts.push(Qt.point(width - (n - 1 - i) * step,
                              height - lw / 2 - Math.min(1, Math.max(0, h[i] / range)) * (height - lw)))
        return pts
    }
    function area(pts) {
        if (pts.length < 2) return []
        return [Qt.point(pts[0].x, height)].concat(pts, [Qt.point(width, height)])
    }
    readonly property var pts: line(history)
    readonly property var pts2: two ? line(history2) : []

    // 15-second divisions in the 90-second trace.
    Repeater {
        model: 5
        Rectangle {
            x: Math.round((index + 1) * spark.width / 6)
            width: 1; height: spark.height; color: T.line; opacity: 0.44
        }
    }
    // Floor and half-way marks.
    Rectangle {
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: 1; color: T.line
    }
    Rectangle {
        anchors { left: parent.left; right: parent.right }
        y: Math.round(parent.height / 2); height: 1; color: T.line; opacity: 0.45
    }

    Shape {
        anchors.fill: parent
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: "transparent"
            fillGradient: LinearGradient {
                x1: 0; y1: 0; x2: 0; y2: spark.height
                GradientStop { position: 0; color: Qt.rgba(spark.tint.r, spark.tint.g, spark.tint.b, spark.two ? 0.18 : 0.32) }
                GradientStop { position: 1; color: Qt.rgba(spark.tint.r, spark.tint.g, spark.tint.b, 0.0) }
            }
            PathPolyline { path: spark.area(spark.pts) }
        }
        ShapePath {
            strokeColor: spark.tint2
            strokeWidth: spark.lineWidth
            fillColor: "transparent"
            joinStyle: ShapePath.RoundJoin
            PathPolyline { path: spark.pts2 }
        }
        ShapePath {
            strokeColor: spark.tint
            strokeWidth: spark.lineWidth
            fillColor: "transparent"
            joinStyle: ShapePath.RoundJoin
            PathPolyline { path: spark.pts }
        }
    }
}

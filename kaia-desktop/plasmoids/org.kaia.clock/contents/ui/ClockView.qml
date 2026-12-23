import QtQuick
import QtQuick.Layouts
import QtQuick.Effects
import "Theme.js" as T

// KAIA // TIME: the time, the week, and the weather at her window (her own
// cache, refreshed by the bot; nothing here goes to the network).
Item {
    id: clock
    implicitWidth: 560
    implicitHeight: 190
    property real glass: T.glassDense

    property var now: new Date()
    Timer { interval: 1000; running: true; repeat: true; triggeredOnStart: true; onTriggered: clock.now = new Date() }

    Exec { id: wx; command: '"$HOME"/.local/bin/kaia-sysinfo weather'; interval: 300000 }

    readonly property var days: ["SUNDAY", "MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY"]
    readonly property var months: ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]

    function p(n) { return n < 10 ? "0" + n : "" + n }
    function isoWeek(d) {
        var t = new Date(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()))
        var day = t.getUTCDay() || 7
        t.setUTCDate(t.getUTCDate() + 4 - day)
        var y0 = new Date(Date.UTC(t.getUTCFullYear(), 0, 1))
        return Math.ceil(((t - y0) / 86400000 + 1) / 7)
    }
    function dayOfYear(d) {
        return Math.round((new Date(d.getFullYear(), d.getMonth(), d.getDate()) - new Date(d.getFullYear(), 0, 1)) / 86400000) + 1
    }
    // Monday of this week, plus i days.
    function weekDay(i) {
        var d = new Date(now.getFullYear(), now.getMonth(), now.getDate())
        d.setDate(d.getDate() - ((d.getDay() + 6) % 7) + i)
        return d
    }

    KaiaPanel {
        glass: clock.glass
        anchors.fill: parent
        channel: "07"
        title: "Local time"
        subtitle: "week " + clock.isoWeek(clock.now) + " · day " + clock.dayOfYear(clock.now)
        accent: T.green

        ColumnLayout {
            anchors.fill: parent
            spacing: 8

            RowLayout {
                Layout.fillWidth: true
                spacing: 18

                Row {
                    Layout.alignment: Qt.AlignVCenter
                    Text {
                        id: hm
                        text: clock.p(clock.now.getHours()) + ":" + clock.p(clock.now.getMinutes())
                        color: T.green
                        font { family: T.mono; pixelSize: 70; weight: Font.DemiBold; letterSpacing: 2 }
                        layer.enabled: GraphicsInfo.api !== GraphicsInfo.Software
                        layer.effect: MultiEffect {
                            shadowEnabled: true
                            shadowColor: T.green
                            shadowBlur: 0.9
                            shadowHorizontalOffset: 0
                            shadowVerticalOffset: 0
                            shadowOpacity: 0.24
                        }
                    }
                    Text {
                        anchors.baseline: hm.baseline
                        text: ":" + clock.p(clock.now.getSeconds())
                        color: T.cyanSoft
                        font { family: T.mono; pixelSize: 26; letterSpacing: 1 }
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.alignment: Qt.AlignVCenter
                    spacing: 2
                    Text {
                        text: clock.days[clock.now.getDay()]
                        color: T.pink
                        font { family: T.mono; pixelSize: 14; letterSpacing: 3 }
                    }
                    Text {
                        text: clock.p(clock.now.getDate()) + " " + clock.months[clock.now.getMonth()] + " " + clock.now.getFullYear()
                        color: T.text
                        font { family: T.mono; pixelSize: 20; letterSpacing: 1.5 }
                    }
                    Text {
                        readonly property var w: wx.value
                        visible: !!(w && w.temp_c !== undefined)
                        text: w ? Math.round(w.temp_c) + "°C " + Math.round(w.temp_c * 9 / 5 + 32) + "°F · " + w.sky
                                  + (w.wind_kmh >= 2 ? " · " + Math.round(w.wind_kmh) + " km/h" : "") : ""
                        color: T.cyanSoft
                        font { family: T.mono; pixelSize: 12 }
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                    }
                    Text {
                        readonly property var w: wx.value
                        visible: !!(w && w.fetched_at)
                        text: w && w.fetched_at ? "at her window · " + T.ago(w.fetched_at, clock.now.getTime() / 1000) : ""
                        color: T.dim
                        font { family: T.mono; pixelSize: 10; letterSpacing: 0.6 }
                    }
                }
            }

            // This week, Monday first.
            Row {
                Layout.fillWidth: true
                spacing: 6
                Repeater {
                    model: 7
                    Rectangle {
                        readonly property var d: clock.weekDay(index)
                        readonly property bool today: d.getDate() === clock.now.getDate() && d.getMonth() === clock.now.getMonth()
                        width: (parent.width - 36) / 7
                        height: 24
                        color: today ? T.alpha(T.green, 0.16) : "transparent"
                        border { width: 1; color: today ? T.green : T.line }
                        Text {
                            anchors.centerIn: parent
                            text: ["MO", "TU", "WE", "TH", "FR", "SA", "SU"][index] + " " + clock.p(parent.d.getDate())
                            color: parent.today ? T.green : (index >= 5 ? T.purple : T.mid)
                            font { family: T.mono; pixelSize: 11; letterSpacing: 0.8 }
                        }
                    }
                }
            }
        }
    }
}

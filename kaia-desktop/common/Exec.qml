import QtQuick
import org.kde.plasma.plasma5support as P5Support

// Runs a command every `interval` ms. `value` holds its output: parsed as
// JSON when `json` is set, else the trimmed text. A run still going when the
// next is due is left to finish.
Item {
    id: exec
    property string command: ""
    property int interval: 5000
    property bool json: true
    property var value: null
    property real at: 0

    P5Support.DataSource {
        id: ds
        engine: "executable"
        onNewData: function (source, data) {
            disconnectSource(source)
            var out = String(data["stdout"] || "")
            if (exec.json) {
                try { exec.value = JSON.parse(out) } catch (e) { return }
            } else {
                exec.value = out.trim()
            }
            exec.at = Date.now() / 1000
        }
    }

    function run() { if (command !== "") ds.connectSource(command) }

    Timer {
        interval: exec.interval
        running: exec.command !== ""
        repeat: true
        triggeredOnStart: true
        onTriggered: exec.run()
    }
}

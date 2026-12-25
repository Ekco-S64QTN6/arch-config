// The media widget's seek bar under real pointer events, with a made-up player.
//   ./install.sh build && QT_QPA_PLATFORM=offscreen /usr/lib/qt6/bin/qmltestrunner -input tests/tst_seekbar.qml
import QtQuick
import QtTest
import "file:///home/ekco/.cache/kaia-desktop/build/org.kaia.media/contents/ui" as Media

Item {
    width: 400; height: 60
    Media.SeekBar { id: bar; x: 50; y: 20; width: 200; height: 18; length: 200e6; position: 20e6 }
    SignalSpy { id: spy; target: bar; signalName: "sought" }

    TestCase {
        name: "SeekBar"; when: windowShown
        function init() { bar.canSeek = true; bar.length = 200e6; bar.position = 20e6; bar.held = -1; spy.clear() }
        function test_a_click_jumps_there() {
            mouseClick(bar, 150, 9)
            compare(spy.count, 1); fuzzyCompare(spy.signalArguments[0][0], 150e6, 1e6)
            fuzzyCompare(bar.shown, 150e6, 1e6)       // stays there until the player answers
            bar.position = 151e6; compare(bar.shown, 151e6)
        }
        function test_the_edge_of_the_line_still_counts() {
            mouseClick(bar, 100, 1); mouseClick(bar, 100, 16); compare(spy.count, 2)
        }
        function test_a_drag_asks_once_when_let_go() {
            mousePress(bar, 20, 9)
            for (var x = 30; x <= 120; x += 10) mouseMove(bar, x, 9, -1, Qt.LeftButton)
            compare(spy.count, 0); fuzzyCompare(bar.shown, 120e6, 1e6)
            bar.position = 21e6                       // the song plays on under the drag
            fuzzyCompare(bar.shown, 120e6, 1e6)
            mouseRelease(bar, 120, 9)
            compare(spy.count, 1); fuzzyCompare(spy.signalArguments[0][0], 120e6, 1e6)
        }
        function test_a_drag_off_the_end_stops_at_the_end() {
            mousePress(bar, 100, 9); mouseMove(bar, 330, 9, -1, Qt.LeftButton); mouseRelease(bar, 330, 9)
            compare(spy.signalArguments[0][0], 200e6)
            mousePress(bar, 100, 9); mouseMove(bar, -40, 9, -1, Qt.LeftButton); mouseRelease(bar, -40, 9)
            compare(spy.signalArguments[1][0], 0)
        }
        function test_a_player_that_cannot_seek_is_left_alone() {
            bar.canSeek = false; mouseClick(bar, 150, 9); compare(spy.count, 0); compare(bar.shown, 20e6)
        }
        function test_a_player_that_never_answers_gets_its_own_place_back() {
            mouseClick(bar, 150, 9); tryCompare(bar, "shown", 20e6, 3000)
        }
        function test_clock() {
            compare(bar.clock(0), "0:00"); compare(bar.clock(65e6), "1:05"); compare(bar.clock(4270e6), "1:11:10")
        }
    }
}

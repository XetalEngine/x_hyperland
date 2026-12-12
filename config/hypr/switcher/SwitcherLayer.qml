import QtQml
import org.kde.layershell 1.0 as LayerShell

QtObject {
    required property QtObject target
    readonly property QtObject surface: target.LayerShell.Window

    Component.onCompleted: {
        surface.scope = "fusion-task-switcher"
        surface.layer = LayerShell.Window.LayerOverlay
        surface.anchors = LayerShell.Window.AnchorNone
        surface.exclusionZone = 0
        surface.keyboardInteractivity = LayerShell.Window.KeyboardInteractivityExclusive
    }
}

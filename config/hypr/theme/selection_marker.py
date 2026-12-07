"""Independent selection edges for Fusion Files; the default is deliberately off."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from language.fusion_language import tr as tr_ui
STYLES = {'none': 'Off', 'curve': 'Glass curve', 'line': 'Ink line'}
DEFAULT = 'none'


def validate(value):
    if not isinstance(value, str) or value not in STYLES:
        raise ValueError('Choose Off, Glass curve or Ink line for the selection marker.')
    return value


def stylesheet(colors, value=DEFAULT):
    validate(value)
    base = 'QTreeWidget#places::item {border-left:0px solid transparent;}\n'
    if value == 'none':
        return base+'QTreeWidget#places::item:selected {border-left:0px solid transparent;}\n'
    width = 3 if value == 'curve' else 2
    radius = 14 if value == 'curve' else 0
    return base+f'''QTreeWidget#places::item:selected {{
        border-left:{width}px solid {colors['Accent']};
        border-top-left-radius:{radius}px; border-bottom-left-radius:{radius}px;
    }}\n'''


def preview():
    from PyQt6.QtCore import Qt, QSize
    from PyQt6.QtGui import QIcon
    from PyQt6.QtWidgets import QTreeWidget, QTreeWidgetItem
    class PlacesPreview(QTreeWidget):
        # Match Fusion Files' PlacesTree: keep the selection out of the
        # disclosure-arrow gutter, including the optional accent edge.
        def drawRow(self, painter, option, index):
            item = self.visualRect(index)
            painter.save();painter.setClipRect(item, Qt.ClipOperation.IntersectClip)
            super().drawRow(painter, option, index);painter.restore()
            branches = option.rect.adjusted(0, 0, 0, 0)
            if self.isRightToLeft():branches.setLeft(item.right()+1)
            else:branches.setRight(item.left()-1)
            if not branches.isEmpty():super().drawBranches(painter, branches, index)
    tree = PlacesPreview();tree.setObjectName('places');tree.setHeaderHidden(True)
    tree.setIndentation(17);tree.setIconSize(QSize(21,21));tree.setFixedWidth(280)
    tree.setMinimumHeight(390);tree.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    tree.setAccessibleName(tr_ui('Fusion Files selection marker preview'))
    tree.setToolTip(tr_ui('Preview only. Select a sample folder to see its selection marker.'))
    def add(parent, title, icon):
        item=QTreeWidgetItem(parent, [title]);item.setData(0,Qt.ItemDataRole.UserRole,icon)
        item.setIcon(0,QIcon.fromTheme(icon));return item
    pc=add(tree,'This PC','computer');add(pc,'Local disk','drive-harddisk')
    quick=add(tree,'Quick access','bookmarks')
    selected=None
    for title,icon in [('Home','user-home'),('Desktop','user-desktop'),('Downloads','folder-download'),
                       ('Documents','folder-documents'),('Pictures','folder-pictures')]:
        item=add(quick,title,icon)
        if title=='Desktop':selected=item
    add(tree,'Network','network-workgroup');add(tree,'Trash','user-trash')
    tree.expandAll();tree.setCurrentItem(selected)
    return tree


def style_preview(tree, value):
    import runtime
    from file_manager.appearance import appearance
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QFont,QIcon
    from PyQt6.QtWidgets import QTreeWidgetItemIterator
    p = runtime.colors()
    actual=appearance()
    tree.setPalette(runtime.palette())
    tree.setFont(QFont(actual['font'],10))
    # Reuse Files' own theme renderer, including its per-theme materials and
    # spacing; a pending selection marker is the only appearance override.
    tree.setStyleSheet(actual['stylesheet']+stylesheet(p,value))
    items=QTreeWidgetItemIterator(tree)
    while items.value():
        item=items.value();name=item.data(0,Qt.ItemDataRole.UserRole)
        path=runtime.icon_library.lookup(actual['iconTheme'],name,tuple(actual['iconSearchPaths']))
        item.setIcon(0,QIcon(str(path)) if path else QIcon.fromTheme(name))
        items+=1

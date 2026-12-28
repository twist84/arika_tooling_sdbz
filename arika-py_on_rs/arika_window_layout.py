"""Default places of the scene editors' dockable windows."""
from PySide6 import QtCore as C, QtWidgets as W

Area, Way = C.Qt.DockWidgetArea, C.Qt.Orientation
SIDE_WIDTH, ARCHIVE_WIDTH, BOTTOM_HEIGHT = 330, 240, 145


def reset_docks(window, right, bottom, left=()):
    """Put every window back where a new editor has it, and show it.

    `right` holds (dock, height) pairs from the top, `bottom` and `left` hold
    docks. Taking all of them out first undoes tabs, nesting and floating.
    """
    columns = [dock for dock, _height in right]
    docks = [*columns, *bottom, *left]
    missed = set(window.findChildren(W.QDockWidget)) - set(docks)
    if missed:
        raise ValueError('no default place for: ' + ', '.join(
            sorted(dock.windowTitle() for dock in missed)))
    for dock in docks:
        dock.setFloating(False)
        window.removeDockWidget(dock)
    for area, way, members in (
            (Area.LeftDockWidgetArea, Way.Vertical, left),
            (Area.RightDockWidgetArea, Way.Vertical, columns),
            (Area.BottomDockWidgetArea, Way.Horizontal, bottom)):
        for dock in members:
            window.addDockWidget(area, dock, way)
    for widget in (*docks, *window.findChildren(
            W.QToolBar, options=C.Qt.FindChildOption.FindDirectChildrenOnly)):
        widget.show()
    window.resizeDocks(columns, [SIDE_WIDTH] * len(columns), Way.Horizontal)
    window.resizeDocks(columns, [height for _dock, height in right],
                       Way.Vertical)
    window.resizeDocks(bottom, [BOTTOM_HEIGHT] * len(bottom), Way.Vertical)
    window.resizeDocks(bottom, [100] * len(bottom), Way.Horizontal)
    if left:
        window.resizeDocks(left, [ARCHIVE_WIDTH] * len(left), Way.Horizontal)

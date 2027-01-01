"""Sizes and default places of the scene editors' windows."""
from PySide6 import QtCore as C, QtWidgets as W

Area, Way = C.Qt.DockWidgetArea, C.Qt.Orientation
SIDE_WIDTH, BOTTOM_HEIGHT = 330, 145
CENTRE_MINIMUM = 240, 160


def reset_docks(window, right, bottom, left=(), shown=None):
    """Put every window back where a new editor has it, and show it.

    `right` holds (dock, height) pairs from the top, `bottom` and `left` hold
    docks. Taking all of them out first undoes tabs, nesting and floating.
    Only those in `shown` are visible then, or all.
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
        widget.setVisible(shown is None or widget not in docks or (
            widget in shown))
    if shown is not None:               # the others take no part in sizes
        right = [pair for pair in right if pair[0] in shown]
        columns = [dock for dock, _height in right]
        bottom, left = ([dock for dock in side if dock in shown]
                        for side in (bottom, left))
    window.resizeDocks(columns, [height for _dock, height in right],
                       Way.Vertical)
    window.resizeDocks(bottom, [BOTTOM_HEIGHT] * len(bottom), Way.Vertical)
    window.resizeDocks(bottom, [100] * len(bottom), Way.Horizontal)
    sides = [*columns, *left]
    window.resizeDocks(sides, [SIDE_WIDTH] * len(sides), Way.Horizontal)


def scrolling(page):
    """Wrap a page so that a small window scrolls it instead of cutting it."""
    area = W.QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(W.QFrame.Shape.NoFrame)
    area.setWidget(page)
    return area


def fit_shown_tab(tabs):
    """Let only the shown tab decide how much room the tabs need.

    Qt otherwise asks for the size of the largest tab, even a hidden one.
    """
    ignored = W.QSizePolicy(W.QSizePolicy.Policy.Ignored,
                            W.QSizePolicy.Policy.Ignored)
    policies = [tabs.widget(index).sizePolicy() for index in range(tabs.count())]

    def update(shown):
        for index, policy in enumerate(policies):
            tabs.widget(index).setSizePolicy(
                policy if index == shown else ignored)

    tabs.currentChanged.connect(update)
    update(tabs.currentIndex())

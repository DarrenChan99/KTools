"""KTools: pulleys, belts, herringbone gears, lightening, holes and sketch layout tools for Fusion.

Install: Utilities > Add-Ins > Scripts and Add-Ins > Add-Ins > the plus, pick this folder, then Run.
A KTools panel appears on the Solid tab. Centre Distance and Bolt Pattern also appear in the
Sketch tab under Create > KTools.
"""
import os
import sys
import adsk.core
import adsk.fusion

from .commands import common
from .commands.pulley_cmd import PulleyCommand
from .commands.belt_cmd import BeltCommand
from .commands.gear_cmd import GearCommand
from .commands.lighten_cmd import LightenCommand
from .commands.smooth_cmd import SmoothCommand
from .commands.hole_cmd import SmartHoleCommand
from .commands.standoff_cmd import StandoffCommand
from .commands.mold_cmd import MoldCommand
from .commands.parts_cmd import PartsCommand
from .commands.review_cmd import ReviewCommand
from .commands.cnc_cmd import CncCommand
from .commands.laser_cmd import LaserCommand
from .commands.ccdist_cmd import CCDistanceCommand
from .commands.bolt_cmd import BoltPatternCommand

PANEL_ID = 'KToolsPanel'
SKETCH_DROP = 'KToolsSketchDrop'
COMMANDS = [PulleyCommand(), BeltCommand(), GearCommand(), LightenCommand(), SmoothCommand(), SmartHoleCommand(), StandoffCommand(), PartsCommand(), ReviewCommand(),
            CncCommand(), LaserCommand(), MoldCommand(), CCDistanceCommand(), BoltPatternCommand()]
SKETCH_TOOLS = ('KToolsCCDistance', 'KToolsBolt')


def _panel(create):
    ui = common.ui()
    ws = ui.workspaces.itemById('FusionSolidEnvironment')
    tab = ws.toolbarTabs.itemById('SolidTab')
    panel = tab.toolbarPanels.itemById(PANEL_ID)
    if panel is None and create:
        panel = tab.toolbarPanels.add(PANEL_ID, 'KTools', 'SolidScriptsAddinsPanel', False)
    return panel


def _sketch_drop(create):
    """KTools dropdown in the sketch Create panel, or None if Fusion names it differently."""
    try:
        panel = common.ui().allToolbarPanels.itemById('SketchCreatePanel')
        drop = panel.controls.itemById(SKETCH_DROP)
        if drop is None and create:
            drop = panel.controls.addDropDown('KTools', os.path.join(common.ROOT, 'resources', 'ccdist'), SKETCH_DROP)
        return drop
    except Exception:
        return None


def _clear():
    """Remove every KTools button. Also run at the start: a copy that is still loaded (an older version, or one that
    crashed) keeps its buttons, and Fusion refuses to add ours beside them."""
    drop = _sketch_drop(False)
    if drop:
        drop.deleteMe()
    panel = _panel(False)
    if panel:
        for c in COMMANDS:
            c.unregister(panel)
        panel.deleteMe()
    for c in COMMANDS:
        c.undefine()


def run(context):
    try:
        _clear()
        panel = _panel(True)
        for i, c in enumerate(COMMANDS):
            if not c.RELEASED:
                continue
            if c.ID == SKETCH_TOOLS[0]:
                panel.controls.addSeparator('KToolsSep')
            c.register(panel)
        drop = _sketch_drop(True)
        if drop:
            for c in COMMANDS:
                if c.ID in SKETCH_TOOLS:
                    drop.controls.addCommand(c.definition())
    except Exception:
        adsk.core.Application.get().userInterface.messageBox(common.support.explain('KTools', 'starting', sys.exc_info()[1]))


def stop(context):
    try:
        for command in COMMANDS:
            if hasattr(command, 'shutdown'):
                command.shutdown()
        _clear()
        common.handlers.clear()
    except Exception:
        adsk.core.Application.get().userInterface.messageBox(common.support.explain('KTools', 'closing', sys.exc_info()[1]))
    finally:
        _forget()


def _forget():
    """Drop KTools' own modules, so the next Run reads the files again. Python would otherwise bring back the old code after an
    update until Fusion itself is restarted."""
    base = common.__name__[:-len('commands.common')]
    for name in [n for n in sys.modules if n.startswith((base + 'commands', base + 'core'))]:
        del sys.modules[name]

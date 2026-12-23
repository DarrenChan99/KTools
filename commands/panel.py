"""A tool that lives in a docked panel instead of a dialog: a web page in a Fusion palette (resources/<PAGE>/panel.html).

The page calls adsk.fusionSendData(action, json) and gets message(); send() goes the other way. Work that Fusion refuses
inside an event of the page, or that must be cut into pieces, runs in fired(), through the custom event EVENT.
"""
import json
import adsk.core
from . import common
from .common import support


class _FromPanel(adsk.core.HTMLEventHandler):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner

    def notify(self, args):
        try:
            self.owner.message(args.action, json.loads(args.data) if args.data else {})
        except Exception as err:
            self.owner.problem('reading the panel', err)


class _Fired(adsk.core.CustomEventHandler):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner

    def notify(self, args):
        try:
            self.owner.fired(json.loads(args.additionalInfo))
        except Exception as err:
            self.owner.problem(self.owner.WORK, err)


class _Closed(adsk.core.UserInterfaceGeneralEventHandler):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner

    def notify(self, args):
        try:
            self.owner.closed()
        except Exception as err:
            self.owner.problem('closing the panel', err)


class _Open(adsk.core.CommandCreatedEventHandler):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner

    def notify(self, args):
        try:
            args.command.isRepeatable = False
            self.owner.show()
        except Exception:
            common.fail(self.owner.NAME)


class PanelCommand(common.Command):
    PALETTE = EVENT = PAGE = ''
    WORK = 'working'                     # what fired() does, for the error text
    SIZE, MIN = (340, 720), (280, 420)

    def __init__(self):
        self.event = None

    def opener(self):
        return _Open(self)

    def show(self):
        palettes = common.ui().palettes
        p = palettes.itemById(self.PALETTE)
        if p is None or self.event is None:
            if p:
                p.deleteMe()                    # left by an older copy of KTools: its handlers are gone
            if self.event is None:
                self._listen()
            page = common.os.path.join(common.ROOT, 'resources', self.PAGE, 'panel.html').replace('\\', '/')
            p = palettes.add(self.PALETTE, self.NAME, page, False, True, True, self.SIZE[0], self.SIZE[1], True)
            h = _FromPanel(self)
            p.incomingFromHTML.add(h)
            c = _Closed(self)
            p.closed.add(c)
            common.handlers.extend((h, c))
            p.setMinimumSize(*self.MIN)
            p.dockingState = adsk.core.PaletteDockingStates.PaletteDockStateRight
        p.isVisible = True

    def _listen(self):
        app = common.app()
        try:
            app.unregisterCustomEvent(self.EVENT)
        except Exception:
            pass
        self.event = app.registerCustomEvent(self.EVENT)
        h = _Fired(self)
        self.event.add(h)
        common.handlers.append(h)

    def shutdown(self):
        """KTools is stopping."""
        if self.event is None:
            return
        self.event = None
        p = common.ui().palettes.itemById(self.PALETTE)
        if p:
            p.deleteMe()
        common.app().unregisterCustomEvent(self.EVENT)

    def send(self, action, data):
        p = common.ui().palettes.itemById(self.PALETTE)
        if p:
            p.sendInfoToHTML(action, json.dumps(data))

    @staticmethod
    def theme():
        now = common.app().preferences.generalPreferences.activeUserInterfaceTheme
        return 'dark' if now == adsk.core.UserInterfaceThemes.DarkBlueUserInterfaceTheme else 'light'

    def say(self, text, error=False, busy=False):
        self.send('status', dict(text=text.split('\nHelp code')[0], error=error, busy=busy))

    def message(self, action, data):
        """Something from the page."""

    def fired(self, data):
        """The custom event."""

    def closed(self):
        """The user closed the panel. The page stays as it is and comes back with show()."""

    def problem(self, stage, err):
        self.say(support.explain(self.NAME, stage, err), error=True)

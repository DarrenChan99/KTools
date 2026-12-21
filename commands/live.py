"""Delayed preview for every KTools dialog.

Typing in a number field restarts a short timer; the preview runs once you pause, not on every
keystroke. Only fireCustomEvent runs off the UI thread; the preview itself runs on Fusion's thread."""
import threading
import uuid
import adsk.core
from . import common


class _Finish(adsk.core.CommandEventHandler):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner

    def notify(self, args):
        self.owner.close()


class PreviewQueue(adsk.core.CustomEventHandler):
    def __init__(self, command, name='KTools', delay=.30):
        super().__init__()
        self.command = command
        self.name = name
        self.delay = delay
        self.app = common.app()
        self.event_id = 'KTools.Preview.' + uuid.uuid4().hex
        self.timer = None
        self.generation = 0
        self.pending = False
        self.finish = _Finish(self)
        self.event = self.app.registerCustomEvent(self.event_id)
        if not self.event:
            raise RuntimeError('Could not start the preview timer.')
        try:
            if not self.event.add(self) or not command.destroy.add(self.finish):
                raise RuntimeError('Could not connect the preview timer.')
        except Exception:
            self.close()
            raise

    def cancel(self):
        self.generation += 1
        if self.timer:
            self.timer.cancel()
        self.timer = None
        self.pending = False

    def schedule(self):
        self.cancel()
        if self.command is None:
            return
        self.pending = True
        self.timer = threading.Timer(self.delay, self._send, args=(self.generation,))
        self.timer.daemon = True
        self.timer.start()

    def _send(self, generation):
        if self.pending and generation == self.generation:
            try:
                if not self.app.fireCustomEvent(self.event_id, str(generation)):
                    raise RuntimeError('Fusion did not accept the preview request.')
            except Exception as err:
                if generation == self.generation:
                    self.pending = False
                    common.support.record(self.name,'Preview','Change a setting to refresh the preview.',str(err))

    def notify(self, args):
        if not self.pending or args.additionalInfo != str(self.generation):
            return
        self.cancel()
        cmd = self.command
        if cmd and cmd.isValid:
            try:
                if cmd.doExecutePreview() is False:
                    raise RuntimeError('Fusion could not refresh the preview.')
            except Exception as err:
                common.support.record(self.name,'Preview','Press Update preview to retry.',str(err))
                info = cmd.commandInputs.itemById('info')
                if info:
                    info.formattedText = 'Press Update preview to try again.'

    def close(self):
        self.cancel()
        if self.command is None:
            return
        self.command = None
        try:
            self.app.unregisterCustomEvent(self.event_id)
        except Exception as err:
            common.support.record(self.name,'Closing','Could not remove the preview event.',str(err))
        self.event = None
        self.finish = None

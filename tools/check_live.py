"""Drive the actual event handlers against simulated Fusion events."""
from check_dialogs import Inputs,NS,COMMANDS
from unittest.mock import patch,Mock
from KTools.commands import common
from KTools.commands.live import PreviewQueue
from pathlib import Path


class Event:
    def add(self,handler):
        self.handler=handler
        return True


def main():
    cmd=next(c for c in COMMANDS if c.NAME=='Lighten')
    inputs=Inputs()
    event=Event()
    fire=Mock(return_value=True)
    bar=Mock()
    app=NS(registerCustomEvent=lambda key:event,fireCustomEvent=fire,
           unregisterCustomEvent=Mock(),userInterface=NS(progressBar=bar))
    command=NS(isValid=True,commandInputs=inputs,destroy=Event(),doExecutePreview=Mock(),
               execute=Event(),executePreview=Event(),inputChanged=Event(),validateInputs=Event())
    args=NS(command=command,isValidResult=True)
    with patch.object(common,'app',return_value=app),patch('threading.Timer') as timer, \
            patch.object(cmd,'_generate') as generate:
        common._Created(cmd).notify(NS(command=command))   # the shared code makes the preview timer
        assert isinstance(cmd.queue,PreviewQueue)
        assert inputs['preview'].value and not cmd.wants_preview(inputs)      # on by itself, but nothing is picked yet
        for i in range(6):
            assert (Path(common.ROOT)/'resources'/'patterns'/str(i)/'16x16.png').exists()
        inputs['part'].selectionCount=1
        tune=inputs['g_tune'].children
        for inp in tune.values():
            inp.objectType='adsk::core::ValueCommandInput'
        inputs['mode'].objectType='adsk::core::DropDownCommandInput'
        for key in ('preview','update'):
            inputs[key].objectType='adsk::core::BoolValueCommandInput'

        def change(inp):
            common._Changed(cmd).notify(NS(input=inp,firingEvent=NS(sender=command)))

        def preview():
            args.isValidResult=True
            common._Preview(cmd).notify(args)
            assert args.isValidResult is False          # OK always runs the full build

        # Auto preview off: an edit builds nothing and starts no timer
        inputs['preview'].value=False
        tune['web'].value=4.*common.MM
        change(tune['web'])
        assert timer.call_count==0 and inputs['info'].text.endswith(common.STALE), inputs['info'].text
        preview()
        assert generate.call_count==0
        # the button builds exactly one preview, and says how long it took
        change(inputs['update'])
        preview()
        assert generate.call_count==1 and 'Preview ' in inputs['info'].text and ' s' in inputs['info'].text
        preview()
        assert generate.call_count==1
        # a press followed by another edit does not build
        change(inputs['update'])
        change(tune['web'])
        preview()
        assert generate.call_count==1
        # a press with a setting out of range does not build and keeps the reason
        tune['web'].value=.1*common.MM
        change(inputs['update'])
        preview()
        assert generate.call_count==1 and 'must be at least' in inputs['info'].text, inputs['info'].text
        tune['web'].value=4.*common.MM

        # Auto preview on: the 1.2.0 timer behaviour
        inputs['preview'].value=True
        change(inputs['preview'])
        assert cmd.wants_preview(inputs)
        generate.reset_mock()
        for value in [4.,4.1,4.2]:
            tune['web'].value=value*common.MM
            change(tune['web'])
        assert timer.call_count==3 and timer.call_args.args[0]==.30, (timer.call_count, timer.call_args, inputs['info'].text)
        queue=cmd.queue
        assert queue.pending and 'Waiting' in inputs['info'].text
        preview()
        assert generate.call_count==0                # still typing
        for call in timer.call_args_list:
            call.args[1](*call.kwargs['args'])
        fire.assert_called_once_with(queue.event_id,str(queue.generation))
        event.handler.notify(NS(additionalInfo=str(queue.generation-1)))
        assert not command.doExecutePreview.called
        event.handler.notify(NS(additionalInfo=str(queue.generation)))
        command.doExecutePreview.assert_called_once()
        bar.reset_mock()
        preview()
        assert generate.call_count==1
        bar.showBusy.assert_called_once()
        bar.hide.assert_called_once()
        with patch.object(cmd,'execute'):            # a second preview in a row replaces the time
            preview()
        assert inputs['info'].text.count('Preview ')==1, inputs['info'].text
        generate.side_effect=ValueError('Check the face.')
        preview()
        assert bar.hide.call_count==2 and 'Check the face' in inputs['info'].text
        generate.side_effect=None
        change(tune['span'])
        stale=queue.generation
        change(inputs['mode'])
        assert not queue.pending and cmd.wants_preview(inputs)
        event.handler.notify(NS(additionalInfo=str(stale)))
        change(tune['span'])
        inputs['preview'].value=False
        change(inputs['preview'])
        assert not queue.pending and not cmd.wants_preview(inputs)
        inputs['preview'].value=True
        change(tune['span'])
        stale=queue.generation
        command.destroy.handler.notify(None)
        queue._send(stale)
        event.handler.notify(NS(additionalInfo=str(stale)))
        cmd.shutdown()
        app.unregisterCustomEvent.assert_called_once()
        assert not queue.pending and command.doExecutePreview.call_count==1
        print('PASS · update button, auto preview, timing, stale events, status, cancellation and close')


if __name__=='__main__':
    main()

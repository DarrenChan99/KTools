"""Local diagnostics. The user controls whether to share them."""
from datetime import datetime
from pathlib import Path
import sys
import traceback
import uuid
from html import escape

LOG = Path.home() / 'KTools' / 'KTools.log'
try:   # the add-in's version, from KTools.manifest next to this folder
    import json
    VERSION = json.loads((Path(__file__).resolve().parent.parent / 'KTools.manifest').read_text())['version']
except Exception:
    VERSION = '?'
GUIDE = {
    'Lighten': 'Select one flat face, try Sketch only and inspect the outline. If it still fails, try Voronoi with Default settings.',
    'Belt': 'Check that the pulleys are aligned and separated. Try two pulleys with Model the teeth off.',
    'Herringbone Gear': 'Try module 1, 24 teeth, 30 degree helix and no bore. If the twist fails, KTools retries with a loft.',
    'Smart Hole': 'Put the sketch on the part face and pick its points. Try Clearance first.',
    'Bolt Pattern': 'Pick a sketch point on the part face. Turn off Cut holes to check the layout first.',
    'Centre Distance': 'Pick a sketch point to start from. Check the belt or chain length.',
    'CNC Plate': 'Nothing was saved. Close the new file without saving it and try again with one plate.',
    'Pulley': 'Try 22 teeth, HTD 5 mm and a round bore. Turn off mounting holes and hub cuts to isolate the problem.',
}


def record(command, stage, message, details=''):
    code=uuid.uuid4().hex[:8].upper()
    try:
        LOG.parent.mkdir(exist_ok=True)
        if LOG.exists() and LOG.stat().st_size>1024*1024:
            LOG.replace(LOG.with_suffix('.previous.log'))
        with LOG.open('a',encoding='utf8') as f:
            f.write(f'\n{datetime.now().isoformat(timespec="seconds")}   {code}   KTools {VERSION}   {command}   {stage}\n')
            f.write(message+'\n')
            if details:
                f.write(f'Technical details   Python {sys.version.split()[0]}   {sys.platform}\n{details}\n')
        return code
    except OSError:
        return None


def explain(command, stage, exc):
    if isinstance(exc, (FileNotFoundError, PermissionError)):
        msg='A required file is missing or locked. Extract the complete KTools folder to a writable location and reopen the add-in.'
    elif isinstance(exc, ValueError) and exc.__class__.__name__ not in ('JSONDecodeError','UnicodeDecodeError') and str(exc) and len(str(exc))<370:
        msg=str(exc)
    else:
        msg=GUIDE.get(command,'Close the dialog and reopen KTools. If this repeats, check the installation folder and restart Fusion.')
    summary=f'{command} could not finish {stage}. {msg}'
    ref=record(command,stage,summary,''.join(traceback.format_exception(type(exc),exc,exc.__traceback__)))
    return summary + (f'\nHelp code {ref} · {LOG}' if ref else '\nThe log could not be saved. Check your home folder permissions.')


def inline(command, stage, exc):
    msg=str(exc) if type(exc) is ValueError or type(exc).__name__ in ('LightenError','BeltError','PulleyError','GearError','FitError','CCError') else explain(command,stage,exc)
    return '<b>Check this</b><br>'+escape(msg).replace('\n','<br>')

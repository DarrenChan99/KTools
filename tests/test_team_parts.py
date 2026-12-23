import json
import os
import sys
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'tools')]
from core import parts  # noqa: E402
import team_parts  # noqa: E402

CHANNEL, MOTOR, BEARING = '1120-0005-0144', '5203-2402-0019', '1611-0514-4008'


def part(n, p='', k='', c=(), copies=1):
    return [dict(n=n, p=p, k=k, c=list(c))] * copies


def test_parts_are_found_by_every_kind_of_name_and_bought_parts_are_not_opened():
    known = team_parts.catalog()
    one = dict(parts=part('Drivetrain v12', c=part(CHANNEL + ' v3', copies=4) + part('Left motor', p=MOTOR, c=part('1120-0003-0096')))
               + part('U-Channel 5 Hole', k=CHANNEL) + part(known[BEARING]) + part('old bearing (2)'))
    two = dict(parts=part('1120-0005-0144_step:1') + part('Side plate') + part('1120-9999-9999', c=part(MOTOR)))
    total, unknown, gone = team_parts.count([one, two], known, {'Old Bearing': BEARING, 'Drivetrain': None})
    assert total == {CHANNEL: [2, 6], MOTOR: [1, 1], BEARING: [1, 2]}
    assert dict(unknown) == {'side plate': 1} and dict(gone) == {'1120-9999-9999': 1}


def test_the_fusion_script_and_the_merge_write_what_the_panel_reads(tmp_path, monkeypatch):
    fusion = types.SimpleNamespace(Design=types.SimpleNamespace(cast=lambda p: p))
    ns = types.SimpleNamespace

    def occ(name, inside=(), loaded=True):
        class O:
            childOccurrences = inside

            @property
            def component(self):
                if not loaded:
                    raise RuntimeError('not loaded')
                return ns(name=name, partNumber=name, attributes=ns(itemByName=lambda g, k: None))
        o = O()
        o.name = name + ':1'
        return o
    root = ns(occurrences=[occ('Secret robot arm', [occ(CHANNEL), occ(CHANNEL)]), occ('Lost', loaded=False)])
    logged = []
    app = ns(activeProduct=ns(rootComponent=root), activeDocument=ns(name='Robot / A v7'), log=logged.append)
    core = ns(Application=ns(get=lambda: app))
    for name, module in (('adsk', ns(core=core, fusion=fusion)), ('adsk.core', core), ('adsk.fusion', fusion)):
        monkeypatch.setitem(sys.modules, name, module)
    monkeypatch.syspath_prepend(os.path.join(ROOT, 'tools', 'PartsUsage'))
    import PartsUsage
    monkeypatch.setattr(PartsUsage, 'folder', lambda: str(tmp_path / 'usage'))
    PartsUsage.run(None)
    app.activeDocument.name = 'Robot / A v8'
    PartsUsage.run(None)                       # a later version replaces the first list
    assert os.listdir(tmp_path / 'usage') == ['Robot_A.json'], logged
    monkeypatch.setattr(parts, 'TEAM', str(tmp_path / 'team_parts.json'))
    team_parts.main(str(tmp_path / 'usage'))
    assert parts.load_team() == {CHANNEL: [1, 2]}
    assert 'obot' not in (tmp_path / 'team_parts.json').read_text()
    (tmp_path / 'team_parts.json').write_text(json.dumps({'parts': [1]}))
    assert parts.load_team() == {}

import io
import os
import ssl
import sys
import urllib.error
import zipfile
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import parts  # noqa: E402

STEP = b'ISO-10303-21;\nHEADER;\nENDSEC;'


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv('KTOOLS_USER_DIR', str(tmp_path))
    return tmp_path


def zipped(**files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w') as z:
        for n, d in files.items():
            z.writestr(n.replace('_step', '.STEP').replace('_txt', '.txt'), d)
    return b.getvalue()


def test_a_part_is_downloaded_once_and_only_its_step_file_is_kept(home):
    asked = []

    def get(url):
        asked.append(url)
        return zipped(a_txt=b'read me', b_step=STEP)
    p = parts.fetch('g', '1120-0005-0144', get=get)
    assert parts.fetch('g', '1120-0005-0144', get=get) == p and len(asked) == 1
    assert open(p, 'rb').read() == STEP and os.listdir(home / 'parts') == ['1120-0005-0144.step']


def test_missing_file_falls_back_to_the_link_on_the_product_page():
    def get(url):
        if url.endswith('/page/'):
            return b'<a href="https://evil.example/content/x.zip"></a><a href="/content/step_files/real.zip">STEP</a>'
        if url.endswith('/real.zip'):
            return zipped(b_step=STEP)
        raise FileNotFoundError(url)
    assert open(parts.fetch('g', '9999-0001', 'page/', get=get), 'rb').read() == STEP


def test_a_web_page_or_a_bad_zip_is_never_cached(home):
    for bad in (b'<html>sorry</html>', b'PK broken', zipped(a_txt=b'no model')):
        with pytest.raises(parts.PartsError, match='no STEP file'):
            parts.fetch('r', 'REV-41-1300', get=lambda url: bad)
    assert not (home / 'parts').exists()


@pytest.mark.parametrize('sku', ['', '../../evil', 'a b c', 'x/y/z', None])
def test_part_numbers_cannot_point_somewhere_else(sku):
    with pytest.raises(parts.PartsError):
        parts.step_urls('g', sku)


def test_no_certificates_falls_back_to_curl(monkeypatch):
    def refuse(*a, **k):
        raise urllib.error.URLError(ssl.SSLCertVerificationError('no certificates'))
    monkeypatch.setattr(parts.urllib.request, 'urlopen', refuse)
    monkeypatch.setattr(parts, '_curl', lambda url: b'from curl')
    assert parts.get('https://www.gobilda.com/x') == b'from curl'


@pytest.mark.parametrize('code', [22, 56])          # HTTP/1 and HTTP/2
def test_curl_404_means_no_such_file(monkeypatch, code):
    done = type('Done', (), dict(returncode=code, stdout=b'', stderr=b'curl: (%d) The requested URL returned error: 404' % code))
    monkeypatch.setattr(parts.subprocess, 'run', lambda *a, **k: done)
    with pytest.raises(FileNotFoundError):
        parts._curl('https://www.revrobotics.com/x')


def test_favorites_and_use_counts_survive_and_a_broken_file_is_not_fatal(home):
    parts.favorite('g|A', True)
    parts.favorite('g|B', True)
    parts.favorite('g|A', False)
    for s, on in (('SKU-1', True), ('SKU-2', True), ('SKU-1', False)):
        parts.star(s, on)
    parts.color(False)
    for s in ('1', '2', '1'):
        parts.used(s)
    assert parts.load_mine() == dict(favorites=['g|B'], sizes=['SKU-2'], used={'1': 2, '2': 1}, recent=['1', '2'], color=False)
    (home / 'my_parts.json').write_text('{broken')
    assert parts.load_mine()['favorites'] == []


MOTOR = '5203 Series Yellow Jacket Planetary Gear Motor (19.2:1 Ratio, 24mm Length 8mm REX Shaft, 312 RPM, 3.3 - 5V Encoder)'


@pytest.mark.parametrize('piece, product, want', [       # as in goBILDA's own colored motor file
    ('5000-0002-0001 motor shield', MOTOR, 'yellow'), ('5000-0002-0001 body', MOTOR, 'aluminum'),
    ('5103 Gearbox Barrel (2 stage, simple)_Gear Blank', MOTOR, 'black'), ('5103 Gearbox Face', MOTOR, 'aluminum'),
    ('5103 Gearbox Shaft (23.5mm Length, Simple)', MOTOR, 'steel'), ('5000-0001-0001 encoder cap', MOTOR, 'black'),
    # from the shop's photos
    ('', '1120 Series U-Channel (5 Hole, 144mm Length)', 'aluminum'), ('', '3601 Series Rhino Wheel (14mm Bore)', 'black'),
    ('', '45 Tooth Hub-Mount Gear (MOD 0.8, 4mm Thick Acetal)', 'black'), ('', '1611 Series Flanged Ball Bearing (8mm REX ID)', 'steel'),
    ('', '2000 Series Dual Mode Servo (25-2, Torque)', 'gray'), ('', 'Compact ServoBlock (43mm Width, For Standard Size H25T Spline Servo)', 'aluminum'),
    ('2800-0004-0008_90128A207', 'Compact ServoBlock (43mm Width)', 'steel'), ('', '3505 Series Lead Screw Pattern Nut (8mm Lead)', 'brass'),
    ('', '3417 Series 5mm HTD Pitch Set-Screw Pinion Timing Belt Pulley (6mm D-Bore, 16 Tooth)', 'aluminum'),
    ('', '4002 Series Flexible Clamping Shaft Coupler (6mm Round Bore)', 'aluminum'), ('', '1225 Series Flat Mount for V-Groove Bearings (1-1)', 'aluminum'), ('', '8mm REX Servo Shaft (24mm Length)', 'steel'),
    ('', '1900 Series Single Servo Arm (32mm)', 'aluminum'), ('', 'RoboClaw 2x7A Motor Controller', 'black'),
    ('', 'XT30 Lead (300mm Length)', 'black'), ('', '3501 Series Lead Screw (8mm Lead, 4 Start, 200mm Length)', 'steel'), ('', 'M4 x 0.7mm Nylock Nut (7mm Hex)', 'steel'),
    ('', '8mm Pitch Acetal Hub-Mount Sprocket (16 Tooth)', 'black'), ('', 'Steel Flywheel (96mm Diameter)', 'steel'), ('', 'Clear Polycarbonate Grid Plate (5 x 44 Hole)', None)])
def test_colors_match_the_real_parts(piece, product, want):
    assert parts.paint(piece, product) == want


def test_component_names_have_no_file_name_characters():
    assert parts.tidy_name('Coupler 6mm to 0.250" / x', 'S-1') == 'Coupler 6mm to 0.250 x' and parts.tidy_name(None, 'S-1') == 'S-1'

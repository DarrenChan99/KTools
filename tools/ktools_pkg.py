"""Make `import KTools` load this checkout, whatever its folder is called (a git clone may be named
anything, and a stale copy called KTools may sit next to it)."""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def use_this_checkout():
    if 'KTools' in sys.modules:
        return
    if os.path.basename(ROOT) == 'KTools':
        sys.path.insert(0, os.path.dirname(ROOT))
        return
    link_dir = os.path.join(tempfile.gettempdir(), 'ktools-pkg-%d' % (abs(hash(ROOT)) % 10**8))
    link = os.path.join(link_dir, 'KTools')
    os.makedirs(link_dir, exist_ok=True)
    if not (os.path.islink(link) and os.path.realpath(link) == os.path.realpath(ROOT)):
        if os.path.lexists(link):
            os.remove(link)
        os.symlink(ROOT, link)
    sys.path.insert(0, link_dir)


use_this_checkout()

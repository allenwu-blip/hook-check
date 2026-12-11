"""Find fonts for the report images.

Order: HOOKCHECK_FONT_DIR, ./fonts next to the repo, ~/Library/Fonts, /Library/Fonts.
Static Noto Sans SC (400/500/700/900) and Inter (Regular/Medium/Bold) look best and are free (OFL).
If they are missing, macOS system fonts are used: Hiragino Sans GB for Chinese, Helvetica for English.
Set HOOKCHECK_SYSTEM_FONTS_ONLY=1 to force the system fonts.
"""
import os
from pathlib import Path
from PIL import ImageFont

ROOT = Path(__file__).resolve().parent.parent
NAMES = {
    'zh': {'h': ['NotoSansSC-900.ttf', 'NotoSansSC-Black.ttf', 'NotoSansSC-700.ttf', 'NotoSansSC-Bold.ttf'],
           'b': ['NotoSansSC-700.ttf', 'NotoSansSC-Bold.ttf'],
           'm': ['NotoSansSC-500.ttf', 'NotoSansSC-Medium.ttf'],
           'r': ['NotoSansSC-400.ttf', 'NotoSansSC-Regular.ttf']},
    'en': {'h': ['InterDisplay-ExtraBold.ttf', 'Inter-ExtraBold.ttf', 'Inter-Bold.ttf'],
           'b': ['Inter-Bold.ttf'],
           'm': ['Inter-Medium.ttf'],
           'r': ['Inter-Regular.ttf']},
}
# (path, index) in macOS system fonts
SYSTEM = {
    'zh': {'h': ('/System/Library/Fonts/Hiragino Sans GB.ttc', 2), 'b': ('/System/Library/Fonts/Hiragino Sans GB.ttc', 2),
           'm': ('/System/Library/Fonts/Hiragino Sans GB.ttc', 2), 'r': ('/System/Library/Fonts/Hiragino Sans GB.ttc', 0)},
    'en': {'h': ('/System/Library/Fonts/Helvetica.ttc', 1), 'b': ('/System/Library/Fonts/Helvetica.ttc', 1),
           'm': ('/System/Library/Fonts/Helvetica.ttc', 0), 'r': ('/System/Library/Fonts/Helvetica.ttc', 0)},
}
_cache = {}


def _dirs():
    ds = []
    if os.environ.get('HOOKCHECK_FONT_DIR'):
        ds.append(Path(os.environ['HOOKCHECK_FONT_DIR']))
    ds += [ROOT / 'fonts', Path.home() / 'Library/Fonts', Path('/Library/Fonts')]
    return ds


def locate(lang, weight):
    """Return (path, index) for a language ('zh' or 'en') and weight ('h' heavy, 'b' bold, 'm' medium, 'r' regular)."""
    k = (lang, weight)
    if k in _cache:
        return _cache[k]
    found = None
    if not os.environ.get('HOOKCHECK_SYSTEM_FONTS_ONLY'):
        for d in _dirs():
            for n in NAMES[lang][weight]:
                if (d / n).exists():
                    found = (str(d / n), 0)
                    break
            if found:
                break
    if not found:
        p, i = SYSTEM[lang][weight]
        if not Path(p).exists():
            raise SystemExit(f'NO_FONT {lang}/{weight}: put Noto Sans SC and Inter .ttf files in {ROOT / "fonts"} or set HOOKCHECK_FONT_DIR')
        found = (p, i)
    _cache[k] = found
    return found


def truetype(lang, weight, size):
    p, i = locate(lang, weight)
    return ImageFont.truetype(p, size, index=i)

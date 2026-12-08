"""AoE4 Access radial reader: speaks Age of Empires IV's controller radial menus.

Runs beside the game and never touches it. While the controller is in use it
reads the middle of the game window with Windows' own text recognition (OCR).
An open radial menu shows the highlighted item's name and its costs there, or
the menu's name when nothing is highlighted. When that text changes, it is
spoken through NVDA, or through a Windows voice if NVDA is not running.

usage: python radial_reader.py [--save]
  --save  keep a picture of every new reading in helper\\debug (for tuning the area)

Stop it with Ctrl+C in its window, or by closing the window.
"""
import asyncio, ctypes, json, os, re, sys, time
from ctypes import wintypes

import cv2
import mss
import numpy as np
import win32gui
from winrt.windows.graphics.imaging import BitmapAlphaMode, BitmapPixelFormat, SoftwareBitmap
from winrt.windows.media.ocr import OcrEngine
from winrt.windows.storage.streams import DataWriter

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, 'radial_reader.log')
CONFIG = os.path.join(HERE, 'config.json')
TITLE = 'Age of Empires IV'

# Area read, in the game's 1920x1080 layout units, relative to the window's
# centre. The radial (610 units across) sits 50 units below the centre; its
# middle shows the item name (320 wide) with the costs under it.
DEFAULTS = {
    'area': [-215, -150, 215, 175],   # left, top, right, bottom
    'active_seconds': 1.5,            # keep reading this long after controller input
    'interval': 0.12,                 # seconds between readings
    'scale': 2.0,                     # enlarge before OCR
}


def load_config():
    cfg = dict(DEFAULTS)
    if os.path.exists(CONFIG):
        with open(CONFIG, encoding='utf-8') as f:
            cfg.update(json.load(f))
    return cfg


def log(msg):
    line = time.strftime('%H:%M:%S ') + msg
    print(line, flush=True)
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(line + '\n')


# ---------------------------------------------------------------- speech

class Speech:
    def __init__(self):
        self.nvda = None
        try:
            dll = ctypes.WinDLL(os.path.join(HERE, 'nvdaControllerClient.dll'))
            dll.nvdaController_speakText.argtypes = [ctypes.c_wchar_p]
            self.nvda = dll
        except OSError:
            pass
        self.sapi = None

    def say(self, text):
        if self.nvda and self.nvda.nvdaController_testIfRunning() == 0:
            self.nvda.nvdaController_cancelSpeech()
            self.nvda.nvdaController_speakText(text)
            return
        if self.sapi is None:
            import win32com.client
            self.sapi = win32com.client.Dispatch('SAPI.SpVoice')
        self.sapi.Speak(text, 1 | 2)  # async, cancel what is being said


# ---------------------------------------------------------------- controller

class XINPUT_GAMEPAD(ctypes.Structure):
    _fields_ = [('wButtons', wintypes.WORD), ('bLeftTrigger', ctypes.c_ubyte),
                ('bRightTrigger', ctypes.c_ubyte), ('sThumbLX', ctypes.c_short),
                ('sThumbLY', ctypes.c_short), ('sThumbRX', ctypes.c_short),
                ('sThumbRY', ctypes.c_short)]


class XINPUT_STATE(ctypes.Structure):
    _fields_ = [('dwPacketNumber', wintypes.DWORD), ('Gamepad', XINPUT_GAMEPAD)]


_xinput = ctypes.WinDLL('xinput1_4')


def controller_busy():
    """True if any controller has a button, trigger or stick in use."""
    st = XINPUT_STATE()
    for i in range(4):
        if _xinput.XInputGetState(i, ctypes.byref(st)) != 0:
            continue
        g = st.Gamepad
        if g.wButtons or g.bLeftTrigger > 30 or g.bRightTrigger > 30:
            return True
        if max(abs(g.sThumbLX), abs(g.sThumbLY), abs(g.sThumbRX), abs(g.sThumbRY)) > 9000:
            return True
    return False


# ---------------------------------------------------------------- screen

def game_rect():
    """The game window's client area in screen pixels, or None."""
    hwnd = win32gui.FindWindow(None, TITLE)
    if not hwnd or win32gui.IsIconic(hwnd):
        return None
    l, t, r, b = win32gui.GetClientRect(hwnd)
    x, y = win32gui.ClientToScreen(hwnd, (0, 0))
    return x, y, r - l, b - t


def area_box(rect, area):
    x, y, w, h = rect
    s = min(w / 1920, h / 1080)
    cx, cy = x + w / 2, y + h / 2
    l, t, r, b = area
    return {'left': int(cx + l * s), 'top': int(cy + t * s),
            'width': int((r - l) * s), 'height': int((b - t) * s)}


# ---------------------------------------------------------------- OCR

_engine = OcrEngine.try_create_from_user_profile_languages()


async def ocr(img_bgra):
    h, w = img_bgra.shape[:2]
    dw = DataWriter()
    dw.write_bytes(img_bgra.tobytes())
    bmp = SoftwareBitmap.create_copy_from_buffer(dw.detach_buffer(), BitmapPixelFormat.BGRA8,
                                                 w, h, BitmapAlphaMode.PREMULTIPLIED)
    res = await _engine.recognize_async(bmp)
    return [ln.text for ln in res.lines]


def prepare(shot, scale):
    img = np.asarray(shot)[:, :, :3]                      # BGRA -> BGR
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    if scale != 1:
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGRA)


def tidy(lines):
    """Keep lines that look like words or costs; join them for speech."""
    keep = []
    for ln in lines:
        ln = re.sub(r'\s+', ' ', ln).strip(' .,:;|_-')
        if len(re.findall(r'[A-Za-z]', ln)) >= 3 or re.fullmatch(r'[\d ]{1,12}', ln):
            keep.append(ln)
    return '. '.join(keep)


# ---------------------------------------------------------------- main

async def main():
    save = '--save' in sys.argv
    cfg = load_config()
    speech = Speech()
    if _engine is None:
        log('Windows text recognition is not available for your language')
        return
    log('AoE4 radial reader started (NVDA %s)' % ('found' if speech.nvda else 'not found'))
    speech.say('A o E 4 radial reader on')
    last_input = 0.0
    spoken = ''
    pending, pending_n = '', 0
    shots = 0
    with mss.mss() as sct:
        while True:
            await asyncio.sleep(cfg['interval'])
            now = time.time()
            if controller_busy():
                last_input = now
            if now - last_input > cfg['active_seconds']:
                continue
            rect = game_rect()
            if not rect or rect[2] < 200:
                continue
            box = area_box(rect, cfg['area'])
            shot = sct.grab(box)
            text = tidy(await ocr(prepare(shot, cfg['scale'])))
            # speak a reading once it is the same twice in a row
            if text == pending:
                pending_n += 1
            else:
                pending, pending_n = text, 1
            if pending_n != 2:
                continue
            if not text:
                spoken = ''
                continue
            if text != spoken:
                spoken = text
                log('say: ' + text)
                speech.say(text)
                if save:
                    os.makedirs(os.path.join(HERE, 'debug'), exist_ok=True)
                    shots += 1
                    cv2.imwrite(os.path.join(HERE, 'debug', '%04d.png' % shots), np.asarray(shot))


if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass

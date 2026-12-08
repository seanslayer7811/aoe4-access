"""Install, re-apply or remove AoE4 Access radial menu narration.

usage: python -I install.py install|restore|status [game folder]

install  writes the patched radial menu XAML as a loose file in
         cardinal\\aoe4access and adds that folder to RelicGame.module, next
         to UI.sga. The game's own archives are not changed (the game refuses
         any changed archive: their table of contents is signed). Run it again
         after every game update.
restore  removes the folder line and the loose file.
status   says what is installed.

The game must be closed.
"""
import os, shutil, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sga, patch_xaml

DEFAULT_GAME = r'C:\Program Files (x86)\Steam\steamapps\common\Age of Empires IV'
XAML = 'ui/hud/controls/relicradialmenu.xaml'
FOLDER = r'cardinal\aoe4access'
SECTION = '[data:common:03]'
LINE = 'folder = ' + FOLDER


def game_running():
    out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq RelicCardinal.exe'],
                         capture_output=True, text=True).stdout
    return 'RelicCardinal.exe' in out


def read_xaml(archive):
    f, ents = sga.read_archive(archive)
    try:
        for e in ents:
            if e[0].lower() == XAML:
                return sga.read_file(f, e)
    finally:
        f.close()
    raise SystemExit('%s not found in %s' % (XAML, archive))


def read_module(path):
    with open(path, 'rb') as f:
        return f.read().decode('utf-8')


def write_module(path, text):
    with open(path + '.tmp', 'wb') as f:
        f.write(text.encode('utf-8'))
    os.replace(path + '.tmp', path)


def module_has_line(text):
    return any(l.strip().lower() == LINE.lower() for l in text.splitlines())


def add_line(text):
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.split(nl)
    try:
        i = [l.strip().lower() for l in lines].index(SECTION)
    except ValueError:
        raise SystemExit(SECTION + ' not found in RelicGame.module; the game layout changed')
    j = i + 1
    while j < len(lines) and lines[j].strip().lower().startswith('required'):
        j += 1
    lines.insert(j, LINE)
    return nl.join(lines)


def remove_line(text):
    nl = '\r\n' if '\r\n' in text else '\n'
    return nl.join(l for l in text.split(nl) if l.strip().lower() != LINE.lower())


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'status'
    game = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_GAME
    ui = os.path.join(game, 'cardinal', 'archives', 'UI.sga')
    old_backup = ui + '.aoe4access-original'      # left by versions 0.1 and 0.2
    module = os.path.join(game, 'RelicGame.module')
    loose = os.path.join(game, FOLDER, *XAML.split('/'))
    if not os.path.exists(ui) or not os.path.exists(module):
        raise SystemExit('Age of Empires IV not found in ' + game)

    patched_archive = patch_xaml.MARKER.encode() in read_xaml(ui)

    if cmd == 'status':
        print('RelicGame.module folder line:', 'yes' if module_has_line(read_module(module)) else 'no')
        print('loose radial menu file:', 'yes' if os.path.exists(loose) else 'no')
        print('UI.sga:', 'PATCHED BY 0.1/0.2 (run install or restore)' if patched_archive else 'original')
        return

    if game_running():
        raise SystemExit('Age of Empires IV is running. Close it first.')

    if patched_archive:
        if not os.path.exists(old_backup):
            raise SystemExit('UI.sga was patched by an old version and its backup is missing; '
                             'verify the game files in Steam, then run this again')
        shutil.copyfile(old_backup, ui)
        print('put the original UI.sga back (old versions changed it)')
    if os.path.exists(old_backup):
        os.remove(old_backup)

    text = read_module(module)

    if cmd == 'restore':
        if module_has_line(text):
            write_module(module, remove_line(text))
        if os.path.isdir(os.path.join(game, FOLDER)):
            shutil.rmtree(os.path.join(game, FOLDER))
        print('removed: the game is back to its original files')
        return

    if cmd != 'install':
        raise SystemExit(__doc__)

    src = read_xaml(ui)
    bom = src.startswith(b'\xef\xbb\xbf')
    out = patch_xaml.patch(src.decode('utf-8-sig'))
    os.makedirs(os.path.dirname(loose), exist_ok=True)
    with open(loose, 'wb') as f:
        f.write((b'\xef\xbb\xbf' if bom else b'') + out.encode('utf-8'))
    if not module_has_line(text):
        write_module(module, add_line(text))
    print('done: radial menu narration installed')


if __name__ == '__main__':
    main()

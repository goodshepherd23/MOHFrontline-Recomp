# Medal of Honor: Frontline (Recompiled) setup.
#
# Builds the game as native code on this PC: it reads YOUR disc, converts the game program
# (files\Moh2RelGC.elf) to a DOL, statically recompiles it with DolRecomp into C, and compiles that
# with a portable clang into the module the bundled ModernGekko runtime runs. Nothing from the game
# is shipped in this kit.
#
# Run by MOHFrontline.exe when needed, with the Python in kit\python; safe to re-run. It needs nothing
# else from Windows (no PowerShell, robocopy, tar or mklink), because Wine and Proton only have
# placeholders for some of those. --root is the app folder (the one with kit\ and runtime\). The game
# files, the build and settings go in --data, which MOHFrontline.exe sets to
# %LOCALAPPDATA%\MOHFrontline-Recomp so app updates leave them alone.
#
# Usage: kit\python\python.exe -I -X utf8 kit\setup.py --root DIR [--data DIR] [--disc FILE]
#                                                      [--rebuild] [--choose-disc]
import argparse
import ctypes
import hashlib
import msvcrt
import os
import re
import shutil
import ssl
import stat
import subprocess
import sys
import time
import traceback
import urllib.error
import urllib.request
import zipfile

# The compiler is downloaded once. The download is pinned and must match its SHA-256.
LLVM_URL = 'https://github.com/mstorsjo/llvm-mingw/releases/download/20260616/llvm-mingw-20260616-ucrt-x86_64.zip'
LLVM_SHA = 'b9b68a4d276e16fa25802aaba458e4638f64b3884c290aaccdc2d87083b6ca35'

# Medal of Honor: Frontline, USA (GMFE69). The recompiled program and its tuning are for this exact file.
GAME_ID = 'GMFE69'
ELF_SHA = '8a3e0c1db8be94a7c1a320ca7586f59dd723d7f8768c2c711565af894fda589c'   # files\Moh2RelGC.elf
DOL_SHA = 'a23783816c14a44c7432badf89ebac29440ae2c214c6cbebcc309c66ff921f52'   # the DOL made from it

ALREADY_RUNNING = 2   # exit code; MOHFrontline.exe then shows no error of its own
CYAN, RED, YELLOW, GREEN = 11, 12, 14, 10   # console text attributes
join, exists = os.path.join, os.path.exists


class Fail(Exception):
    """Stops the setup with a message for the player."""


# ---------------------------------------------------------------- output

log = None


def to_log(text):
    try:
        if log:
            log.write(text + '\n')
            log.flush()
    except (OSError, ValueError):
        pass   # a full disk must not hide the message that says so


def say(text='', colour=None):
    """Prints a line and adds it to setup.log."""
    to_log(text)
    con, old = None, None
    if colour and os.name == 'nt' and sys.stdout and sys.stdout.isatty():
        con, old = console_attributes()
    try:
        if old is not None:
            sys.stdout.flush()
            ctypes.windll.kernel32.SetConsoleTextAttribute(con, (old & 0xF0) | colour)
        print(text, flush=True)
    except OSError:
        pass   # the window went away; the log has the text
    finally:
        if old is not None:
            ctypes.windll.kernel32.SetConsoleTextAttribute(con, old)


def console_attributes():
    k = ctypes.windll.kernel32
    k.GetStdHandle.restype = ctypes.c_void_p
    con = ctypes.c_void_p(k.GetStdHandle(-11))
    info = (ctypes.c_ushort * 11)()   # CONSOLE_SCREEN_BUFFER_INFO; wAttributes is the fifth WORD
    return (con, info[4]) if k.GetConsoleScreenBufferInfo(con, info) else (None, None)


def step(text):
    say()
    say('== ' + text, CYAN)


def run(cmd, keep=None, last=None, env=None):
    """Runs a program and passes its output on: every line, those matching keep, or the last few."""
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         env=env, text=True, encoding='utf-8', errors='replace')
    tail = []
    for line in p.stdout:
        line = line.rstrip()
        if last:
            tail = (tail + [line])[-last:]
        elif not keep or re.search(keep, line, re.I):
            say(line)
    for line in tail:
        say(line)
    return p.wait()


# ---------------------------------------------------------------- files

def patiently(action, *args):
    """Retries for a few seconds: virus scanners hold new files open for a moment."""
    for wait in (0.2, 0.5, 1, 2, 4, 0):
        try:
            return action(*args)
        except PermissionError:
            if not wait:
                raise
            time.sleep(wait)


def sha(path):
    with open(path, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def inside(path, folder):
    """True if path is folder or in it, also when reached through links or other names."""
    path, folder = (os.path.normcase(os.path.realpath(p)) for p in (path, folder))
    return path == folder or path.startswith(folder.rstrip(os.sep) + os.sep)


def long(path):
    """The form Windows accepts beyond 260 characters."""
    path = os.path.abspath(path)
    if os.name != 'nt' or path.startswith('\\\\?\\'):
        return path
    return '\\\\?\\UNC' + path[1:] if path.startswith('\\\\') else '\\\\?\\' + path


def read_text(path):
    """A small text file, trimmed; '' if missing. Kits before v0.3.1 wrote these in the PC's ANSI code page."""
    try:
        with open(path, 'rb') as f:
            raw = f.read()
    except FileNotFoundError:
        return ''
    try:
        return raw.decode('utf-8-sig').strip()
    except UnicodeDecodeError:
        return raw.decode('mbcs' if os.name == 'nt' else 'latin-1', 'replace').strip()


def write_text(path, text):
    with open(path, 'w', encoding='utf-8', newline='\r\n') as f:
        f.write(text + '\n')


def remove(path):
    try:
        patiently(os.remove, path)
    except FileNotFoundError:
        pass


def is_link(path):
    """True for a junction or symbolic link."""
    try:
        s = os.lstat(path)
    except OSError:
        return False
    return stat.S_ISLNK(s.st_mode) or bool(getattr(s, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def remove_tree(path):
    """Deletes a folder. A link is only unlinked: what it points to is never touched."""
    def again(action, p, error):
        if isinstance(error, FileNotFoundError):
            return
        os.chmod(p, stat.S_IWRITE)
        patiently(action, p)
    if is_link(path):
        unlink_folder(path)
    elif exists(path):
        shutil.rmtree(path, onexc=again)


def unlink_folder(path):
    try:
        os.rmdir(path)    # a junction or folder link on Windows
    except OSError:
        os.unlink(path)   # under Wine a link can be a plain symbolic link


def copy_tree(src, dst, overwrite):
    for folder, _, files in os.walk(src):
        to = os.path.normpath(join(dst, os.path.relpath(folder, src)))
        os.makedirs(to, exist_ok=True)
        for f in files:
            if overwrite or not exists(join(to, f)):
                shutil.copyfile(join(folder, f), join(to, f))


def read_id(path):
    with open(path, 'rb') as f:
        return f.read(6).decode('ascii', 'replace')


# ---------------------------------------------------------------- download

def writing(action, *args):
    """A full or protected disk is not a connection problem: say so, and do not retry."""
    try:
        return action(*args)
    except OSError as e:
        raise Fail('Could not save the download: %s. Setup needs about 3 GB of free space.' % e) from e


def fetch_with_system(url, out):
    """Windows' own downloader, which also knows automatic proxy settings (a PAC script or WPAD)."""
    result = ctypes.windll.urlmon.URLDownloadToFileW(None, ctypes.c_wchar_p(url), ctypes.c_wchar_p(out), 0, None)
    if result:
        raise OSError('system download error 0x%08X' % (result & 0xFFFFFFFF))


def fetch(url, out, context=None):
    request = urllib.request.Request(url, headers={'User-Agent': 'MOHFrontline-setup'})
    with urllib.request.urlopen(request, timeout=60, context=context) as r, writing(open, out, 'wb') as f:
        total, done, shown = int(r.headers.get('Content-Length') or 0), 0, 0
        while block := r.read(1 << 20):
            writing(f.write, block)
            done += len(block)
            if total and done * 10 // total > shown:
                shown = done * 10 // total
                say('  %d%% of %d MB' % (shown * 10, total >> 20))
    if total and done != total:
        raise OSError('the connection closed early')


def download(url, want, out):
    """Downloads a pinned file. Its SHA-256 decides whether it is accepted, not the connection, so a PC
    without the needed root certificates (Windows only fetches those on demand, for its own programs;
    a bare Wine has none) may download it without checking the server's certificate."""
    context, error = None, None
    for attempt in range(5):
        if attempt and context is None:
            time.sleep(2 * attempt)
        try:
            if attempt in (2, 4):
                fetch_with_system(url, out)
            else:
                fetch(url, out, context)
            if sha(out) == want:
                return
            error = 'the file failed its checksum'
        except (OSError, urllib.error.URLError) as e:
            error = getattr(e, 'reason', None) or e
            if isinstance(error, ssl.SSLCertVerificationError) and context is None:
                context = ssl._create_unverified_context()
                continue
        remove(out)
        say('  The download failed (%s)%s' % (error, '; trying again ...' if attempt < 4 else '.'))
    raise Fail('Could not download %s: %s. Check the internet connection and start the game '
               'again, or download that file with your browser and save it as %s.' % (url, error, out))


def get_llvm(tools):
    """Downloads and unpacks the compiler once; a marker records the checksum, so a changed pin replaces it."""
    dest, marker = join(tools, 'llvm-mingw'), join(tools, 'llvm-mingw', '.pinned')
    if read_text(marker) == LLVM_SHA:
        return dest
    dl = join(tools, 'downloads')
    os.makedirs(dl, exist_ok=True)
    packed, tmp = join(dl, 'llvm.zip'), long(join(dl, 'llvm.x'))
    if not exists(packed) or sha(packed) != LLVM_SHA:
        say('Downloading %s ...' % LLVM_URL.rsplit('/', 1)[1])
        download(LLVM_URL, LLVM_SHA, packed)
    say('Unpacking it ...')
    remove_tree(long(dest))
    remove_tree(tmp)
    with zipfile.ZipFile(packed) as z:
        z.extractall(tmp)
    inner = os.listdir(tmp)
    patiently(os.rename, join(tmp, inner[0]) if len(inner) == 1 else tmp, long(dest))
    remove_tree(tmp)
    remove(packed)
    write_text(marker, LLVM_SHA)
    return dest


# ---------------------------------------------------------------- disc picker

def pick_disc():
    """The system's open-file dialog, in front of everything. Returns None if cancelled."""
    from ctypes import wintypes as w

    class OPENFILENAME(ctypes.Structure):
        _fields_ = [('lStructSize', w.DWORD), ('hwndOwner', w.HWND), ('hInstance', w.HINSTANCE),
                    ('lpstrFilter', w.LPCWSTR), ('lpstrCustomFilter', w.LPWSTR), ('nMaxCustFilter', w.DWORD),
                    ('nFilterIndex', w.DWORD), ('lpstrFile', ctypes.c_void_p), ('nMaxFile', w.DWORD),
                    ('lpstrFileTitle', w.LPWSTR), ('nMaxFileTitle', w.DWORD), ('lpstrInitialDir', w.LPCWSTR),
                    ('lpstrTitle', w.LPCWSTR), ('Flags', w.DWORD), ('nFileOffset', w.WORD),
                    ('nFileExtension', w.WORD), ('lpstrDefExt', w.LPCWSTR), ('lCustData', w.LPARAM),
                    ('lpfnHook', ctypes.c_void_p), ('lpTemplateName', w.LPCWSTR), ('pvReserved', ctypes.c_void_p),
                    ('dwReserved', w.DWORD), ('FlagsEx', w.DWORD)]

    user32, ole32 = ctypes.windll.user32, ctypes.windll.ole32
    dialog = ctypes.windll.comdlg32.GetOpenFileNameW
    dialog.argtypes, dialog.restype = [ctypes.POINTER(OPENFILENAME)], w.BOOL
    user32.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD] + [ctypes.c_int] * 4 + \
        [w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID]
    user32.CreateWindowExW.restype = w.HWND
    user32.SetForegroundWindow.argtypes = user32.DestroyWindow.argtypes = [w.HWND]
    ole32.CoInitializeEx(None, 2)
    # An invisible topmost owner, so the dialog does not open behind a launcher's window.
    owner = user32.CreateWindowExW(0x88, 'Static', None, 0x80000000, 0, 0, 0, 0, None, None, None, None)
    user32.SetForegroundWindow(owner)
    path = ctypes.create_unicode_buffer(32768)
    o = OPENFILENAME(lStructSize=ctypes.sizeof(OPENFILENAME), hwndOwner=owner,
                     lpstrFilter='GameCube disc image (*.iso;*.gcm;*.ciso)\0*.iso;*.gcm;*.ciso\0'
                                 'Extracted disc program (Moh2RelGC.elf)\0Moh2RelGC.elf\0',
                     nFilterIndex=1, lpstrFile=ctypes.addressof(path), nMaxFile=len(path),
                     lpstrTitle='Choose your Medal of Honor: Frontline disc',
                     Flags=0x81804)   # explorer style, the file must exist, no read-only box
    try:
        if dialog(ctypes.byref(o)):
            return path.value
        error = ctypes.windll.comdlg32.CommDlgExtendedError()
        if error:
            raise Fail('Could not open the file dialog (error 0x%04X).' % error)
        return None
    finally:
        user32.DestroyWindow(owner)


# ---------------------------------------------------------------- setup

def link_or_copy(src, dst):
    """Makes dst show the player's extracted folder without copying it: a junction, or where that
    does not work (Wine, network drives) a copy."""
    try:
        import _winapi
        _winapi.CreateJunction(src, dst)
        if exists(join(dst, 'Moh2RelGC.elf')):
            return
    except (OSError, ImportError):
        pass
    if is_link(dst):
        unlink_folder(dst)
    say('Copying the extracted disc (about 1.4 GB), because it cannot be linked here ...')
    copy_tree(src, dst, overwrite=True)


def prepare_disc(a, data, game, runtime, kit):
    """Finds the disc and gets its files into game\\. Returns False if the player kept the current disc."""
    python = [sys.executable, '-I', '-X', 'utf8']
    saved = read_text(join(data, 'disc.txt'))
    if not (saved and exists(saved)):
        saved = None
    disc = a.disc or (None if a.choose_disc else saved)
    if not disc:
        say('Choose your Medal of Honor: Frontline (USA) disc image (.iso / .gcm / .ciso),')
        say('or, for a disc extracted with Dolphin, the files\\Moh2RelGC.elf inside it.')
        say('(.rvz, .gcz or .nkit: convert to ISO first in Dolphin, see README.)')
        disc = pick_disc()
        if not disc:
            if a.choose_disc and saved:
                say('Keeping ' + saved)
                return False
            raise Fail('No disc chosen.')
    disc = os.path.abspath(disc)
    if not exists(disc):
        raise Fail('%s does not exist.' % disc)
    if os.path.isdir(disc):
        if not exists(join(disc, 'files', 'Moh2RelGC.elf')):
            raise Fail('%s is a folder without files\\Moh2RelGC.elf.' % disc)
        disc = join(disc, 'files', 'Moh2RelGC.elf')
    ext = os.path.splitext(disc)[1].lower()
    stub, elf = join(game, 'sys', 'main-stub.dol'), join(game, 'files', 'Moh2RelGC.elf')
    own = ("That disc is inside setup's own game folder (%s), which setup replaces. Choose your disc image or "
           'your own extracted disc, or move it out of there first.' % game)
    wrong = 'This disc is %s, not Medal of Honor: Frontline USA (' + GAME_ID + ').'

    if ext in ('.iso', '.gcm', '.ciso'):
        mark = join(game, '.extracted-from')
        if os.path.normcase(read_text(mark)) != os.path.normcase(disc) or not exists(elf):
            image, temp = disc, join(data, 'disc-temp.iso')
            try:
                if ext == '.ciso':
                    say('Unpacking the CISO to a temporary ISO (about 1.4 GB, deleted afterwards) ...')
                    if run(python + [join(kit, 'ciso2iso.py'), disc, temp]):
                        raise Fail('Could not read that CISO image.')
                    image = temp
                found = read_id(image)
                if found != GAME_ID:
                    raise Fail(wrong % found)
                if inside(disc, game):
                    raise Fail(own)
                say('Extracting the disc (about 1.4 GB) ...')
                remove_game(game)
                if run([join(runtime, 'dolrecomp.exe'), 'extract', image, game], last=3) or not exists(elf):
                    raise Fail('Could not extract that disc image.')
            finally:
                try:
                    remove(temp)
                except OSError:
                    pass   # only a leftover; the next CISO overwrites it
            patiently(os.replace, join(game, 'sys', 'main.dol'), stub)
            write_text(mark, disc)
    elif os.path.basename(disc).lower() == 'moh2relgc.elf':
        source = os.path.dirname(os.path.dirname(disc))
        if inside(source, game):
            raise Fail(own)
        if not exists(join(source, 'sys', 'boot.bin')):
            raise Fail('%s has no sys\\boot.bin; choose the Moh2RelGC.elf of a complete extracted disc.' % source)
        found = read_id(join(source, 'sys', 'boot.bin'))
        if found != GAME_ID:
            raise Fail(wrong % found)
        mark = join(game, '.copied-from')
        if os.path.normcase(read_text(mark)) != os.path.normcase(source) or not exists(elf):
            # The game reads its data straight from your extracted folder where that can be linked.
            remove_game(game)
            copy_tree(join(source, 'sys'), join(game, 'sys'), overwrite=True)
            patiently(os.replace, join(game, 'sys', 'main.dol'), stub)
            link_or_copy(join(source, 'files'), join(game, 'files'))
            if not exists(elf):
                raise Fail('Could not link %s.' % join(source, 'files'))
            if not is_link(join(game, 'files')):
                write_text(mark, source)
    else:
        raise Fail('%s is not a .iso/.gcm/.ciso image or Moh2RelGC.elf. Convert other formats to ISO in '
                   'Dolphin first.' % disc)
    write_text(join(data, 'disc.txt'), disc)
    if sha(elf) != ELF_SHA:
        raise Fail("This disc's game program (Moh2RelGC.elf) is not the revision this kit supports (the USA release).")
    say('Disc: ' + disc)
    return True


def remove_game(game):
    """game\\files may be a link to YOUR extracted disc: unlink it first, so removing game\\ can never
    reach through it and delete the disc's files."""
    if is_link(join(game, 'files')):
        unlink_folder(join(game, 'files'))
    remove_tree(game)


def setup(a, root, data):
    kit, runtime, tools = join(root, 'kit'), join(root, 'runtime'), join(data, 'tools')
    game, build, module, user = (join(data, d) for d in ('game', 'build', 'module', 'user'))
    python = [sys.executable, '-I', '-X', 'utf8']
    dolrecomp = join(runtime, 'dolrecomp.exe')
    for f in (join(runtime, 'moderngekko-run.exe'), dolrecomp, join(kit, 'build_module.py')):
        if not exists(f):
            raise Fail('This kit is incomplete: %s is missing. Reinstall it.' % f)
    # The build inputs' version: kit updates that keep it do not rebuild the game.
    version = read_text(join(kit, 'build-version.txt'))
    for d in (tools, game, module, user):
        os.makedirs(d, exist_ok=True)

    step('Your Medal of Honor: Frontline disc')
    if not prepare_disc(a, data, game, runtime, kit):
        return

    step('Preparing the game program')
    dol = join(game, 'sys', 'main.dol')
    if run(python + [join(kit, 'elf2dol.py'), join(game, 'files', 'Moh2RelGC.elf'), dol]) or sha(dol) != DOL_SHA:
        raise Fail('Could not convert Moh2RelGC.elf to a DOL.')

    # Settings: the kit's defaults fill in only what is missing, so your own changes stay.
    copy_tree(join(kit, 'user'), user, overwrite=False)
    # The runtime never creates this folder; without it every start recompiles shaders.
    os.makedirs(join(user, 'Cache', 'Shaders'), exist_ok=True)

    # kit\patch_data.py edits the extracted disc files (Gerritt waits for the player in Operation
    # Rapunzel, issue #7; EXIT TO DESKTOP in the pause menu; ADVANCED VIDEO in Options; Xbox button
    # prompts); it only touches files that match the original disc and keeps a backup in
    # game\data-patch-backup. A linked extracted disc is yours, so it is left alone.
    # MOHFrontline.exe runs this setup again (no rebuild) while game\.data-patch-3 is missing.
    # It stays missing when a file could not be read or written (exit code 3), so the next start tries again.
    step('Game-data fixes')
    code = 0
    if is_link(join(game, 'files')):
        say('Skipped: game\\files links to your own extracted disc folder, which setup does not change.')
    else:
        code = run(python + [join(kit, 'patch_data.py'), join(game, 'files')])
        if code:
            say('A game-data fix was not applied (see above); the game runs without it.', YELLOW)
    if code == 3:
        remove(join(game, '.data-patch-3'))
    else:
        write_text(join(game, '.data-patch-3'),
                   'Gerritt waits for the player (issue #7), Exit to Desktop, Advanced Video, Xbox button prompts')

    dll, stamp = join(module, 'gGMFE69_recomp.dll'), join(module, '.kit-build')
    if not a.rebuild and exists(dll) and version and read_text(stamp) == version:
        step('The game is already built for this kit version.')
        return

    step('Build tools (portable clang; about 600 MB, kept in tools\\)')
    clang = join(get_llvm(tools), 'bin')
    if not exists(join(clang, 'clang.exe')):
        raise Fail('The build tools are incomplete: %s is missing.' % join(clang, 'clang.exe'))

    step('Recompiling the game program to C (DolRecomp)')
    remove_tree(build)
    copy_tree(join(kit, 'module-src'), build, overwrite=True)
    jobs = '-j%d' % (os.cpu_count() or 4)
    env = dict(os.environ,
               DOLRECOMP_SEMANTICS='fast',              # host floating point; see README
               DOLRECOMP_C_SPARSE_ENTRIES='1',          # chunk entry switch only at real entry points; see README
               DOLRECOMP_C_CHUNK_INSTRUCTIONS='1024',   # smaller chunks: about half the compile time, same speed
               DOLRECOMP_C_INJECT=join(kit, 'inject.txt'))   # game-specific fixes (Hor+ widescreen)
    if run([dolrecomp, jobs, '--backend=c', '--cpu', 'gekko', '--gamecube', dol, build],
           keep='chunks|direct|fast|sparse|inject|error', env=env) or \
            not exists(join(build, 'generated', 'generated.h')):
        raise Fail('DolRecomp failed.')
    shutil.copyfile(dol, join(build, 'generated', 'main.dol'))

    step('Compiling the game (30 to 60 minutes on a laptop, about 15 on a fast desktop; this window shows progress)')
    cmd = python + [join(kit, 'build_module.py'), '--root', build, '--clang', clang, '--python', sys.executable,
                    '--out', dll, jobs]
    profile = join(kit, 'profile', 'merged.profdata')
    if exists(profile):
        cmd += ['--profile-use', profile]
    remove(dll)
    if run(cmd) or not exists(dll):
        raise Fail('The game did not compile. See %s.' % join(data, 'setup.log'))
    try:
        remove_tree(join(build, 'obj'))   # ~1 GB of objects; the C stays for a rebuild
    except OSError:
        pass

    write_text(stamp, version)
    say()
    say('Setup complete. Starting Medal of Honor: Frontline...', GREEN)


def main():
    global log
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', required=True)
    ap.add_argument('--data')
    ap.add_argument('--disc')
    ap.add_argument('--rebuild', action='store_true')
    ap.add_argument('--choose-disc', action='store_true',
                    help='ask for a disc even if one is saved; cancelling keeps the saved one')
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    data = os.path.abspath(a.data or a.root)
    os.makedirs(data, exist_ok=True)
    if sys.stdout:
        sys.stdout.reconfigure(errors='replace')
    # One setup at a time: a second one would delete the files the first is building. Windows frees the
    # lock when this process ends, however it ends.
    lock = open(join(data, 'setup.lock'), 'a+b')
    try:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        text = 'Setup is already running in another window. The game starts when it is finished.'
        print(text, flush=True)
        if sys.stdout and sys.stdout.isatty():
            ctypes.windll.user32.MessageBoxW(None, text, 'Medal of Honor: Frontline', 0x10040)
        return ALREADY_RUNNING
    log = open(join(data, 'setup.log'), 'w', encoding='utf-8')
    to_log('Medal of Honor: Frontline setup %s, %s, %s'
           % (read_text(join(root, 'kit', 'kit-version.txt')), time.strftime('%Y-%m-%d %H:%M'), platform()))
    try:
        setup(a, root, data)
        return 0
    except Fail as e:
        message = str(e)
    except KeyboardInterrupt:
        message = 'Stopped.'
    except Exception as e:
        to_log(traceback.format_exc())
        message = '%s: %s' % (type(e).__name__, e)
    say()
    say('SETUP FAILED: ' + message, RED)
    return 1


def platform():
    """The Windows version, and Wine's if this is Wine or Proton (for bug reports)."""
    v = sys.getwindowsversion()
    text = 'Windows %d.%d.%d' % (v.major, v.minor, v.build)
    try:
        wine = ctypes.CDLL('ntdll').wine_get_version
        wine.restype = ctypes.c_char_p
        text += ', Wine ' + wine().decode()
    except (AttributeError, OSError):
        pass
    return text


if __name__ == '__main__':
    sys.exit(main())

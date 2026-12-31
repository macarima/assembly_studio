#!/usr/bin/env python3
"""package.py BUILD PYTHON WHEELS JMODS RCODESIGN OUT x64 | arm64 BUSCO_WHEELS BUSCO_PROGRAMS: puts AssemblyStudio.app together on Linux.

BUILD: macos-arm64 or macos-x64 output of build.sh; PYTHON: unpacked conda-forge python 3.13 for osx-arm64 or osx-64 with its libraries;
WHEELS: folder with the unpacked wheels of PySide6-Essentials, shiboken6, psutil, numpy, igraph and texttable;
JMODS: jmods folder of a JDK 21 for the Mac, see ports/fastqc/build.sh; RCODESIGN: from "cargo install apple-codesign"
BUSCO_WHEELS: see ports/busco/pylib.sh; BUSCO_PROGRAMS: made by ports/busco/mac/programs.py. The version for Intel has no BUSCO.
"""
import glob
import os
import plistlib
import shutil
import struct
import subprocess
import sys

VERSION = '0.5'
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(HERE)
build, py, wheels, jmods, rcodesign, out = map(os.path.abspath, sys.argv[1:7])
app = os.path.join(out, 'AssemblyStudio.app')
res = os.path.join(app, 'Contents', 'Resources')
rt = os.path.join(res, 'runtime')
site = os.path.join(rt, 'lib', 'python3.13', 'site-packages')
ARCH = sys.argv[7]
CPU = {'arm64': 0x0100000C, 'x64': 0x01000007}[ARCH]


def thin(path):
    """keep only the part of a universal binary for our processor"""
    with open(path, 'rb') as f:
        d = f.read()
    if d[:4] != b'\xca\xfe\xba\xbe':
        return
    for i in range(struct.unpack('>I', d[4:8])[0]):
        cpu, _, off, size, _ = struct.unpack('>5I', d[8 + 20 * i:28 + 20 * i])
        if cpu == CPU:
            with open(path, 'wb') as f:
                f.write(d[off:off + size])
            return
    raise SystemExit(f'no {ARCH} part: ' + path)


def copy(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy(src, dst)


def is_macho(path):
    with open(path, 'rb') as f:
        return f.read(4) in (b'\xcf\xfa\xed\xfe', b'\xca\xfe\xba\xbe')


shutil.rmtree(app, ignore_errors=True)
os.makedirs(os.path.join(app, 'Contents', 'MacOS'))

# Python
drop = ('test', 'idlelib', 'ensurepip', 'turtledemo', 'tkinter', 'venv', 'pydoc_data', 'site-packages', '__pycache__', 'config-3.13-darwin')
shutil.copytree(os.path.join(py, 'lib', 'python3.13'), os.path.join(rt, 'lib', 'python3.13'), ignore=shutil.ignore_patterns(*drop, '*.a'))
for n in ('_tkinter*', '_curses*', 'readline*', '_test*', '_xx*'):
    for f in glob.glob(os.path.join(rt, 'lib', 'python3.13', 'lib-dynload', n)):
        os.unlink(f)
copy(os.path.join(py, 'bin', 'python3.13'), os.path.join(rt, 'bin', 'python3'))
for n in ('libpython3.13', 'libbz2', 'libcrypto.3', 'libssl.3', 'libexpat.1', 'libffi.8', 'liblzma.5', 'libmpdec.4', 'libsqlite3', 'libz.1'):
    copy(os.path.join(py, 'lib', n + '.dylib'), os.path.join(rt, 'lib', n + '.dylib'))
for d in glob.glob(os.path.join(py, 'info', '*', 'info', 'licenses')):
    shutil.copytree(d, os.path.join(res, 'licenses', d.split(os.sep)[-3]))

# Qt
os.makedirs(site)
for d in ('shiboken6', 'psutil'):
    shutil.copytree(os.path.join(wheels, d), os.path.join(site, d), ignore=shutil.ignore_patterns('tests', '*.pyi', '__pycache__'))
subprocess.check_call([os.path.join(SRC, 'ports', 'common', 'copy_numpy.sh'), wheels, site])
for d in glob.glob(os.path.join(wheels, '*.dist-info')):
    shutil.copytree(d, os.path.join(site, os.path.basename(d)))
Q, q = os.path.join(wheels, 'PySide6'), os.path.join(site, 'PySide6')
for n in ('__init__.py', '_config.py', '_git_pyside_version.py', 'QtCore.abi3.so', 'QtGui.abi3.so', 'QtWidgets.abi3.so', 'libpyside6.abi3.6.9.dylib'):
    copy(os.path.join(Q, n), os.path.join(q, n))
for n in ('QtCore', 'QtGui', 'QtWidgets', 'QtDBus'):
    shutil.copytree(os.path.join(Q, 'Qt', 'lib', n + '.framework'), os.path.join(q, 'Qt', 'lib', n + '.framework'),
                    ignore=shutil.ignore_patterns('Headers', '*.prl'))
for n in ('platforms/libqcocoa', 'platforms/libqoffscreen', 'styles/libqmacstyle', 'imageformats/libqicns'):
    copy(os.path.join(Q, 'Qt', 'plugins', n + '.dylib'), os.path.join(q, 'Qt', 'plugins', n + '.dylib'))
# OK, Cancel and the like in Korean
copy(os.path.join(Q, 'Qt', 'translations', 'qtbase_ko.qm'), os.path.join(q, 'Qt', 'translations', 'qtbase_ko.qm'))

# engines, examples, window
subprocess.check_call([os.path.join(HERE, 'install_engines.sh'), build, res, jmods])
subprocess.check_call(['bash', os.path.join(SRC, 'ports', 'ntjoin', 'pylib.sh'), wheels, os.path.join(res, 'engines', 'ntjoin', 'pylib')])
if ARCH == 'arm64':
    subprocess.check_call([os.path.join(SRC, 'ports', 'busco', 'install_engine.sh'), os.path.join(res, 'engines', 'busco'), *sys.argv[8:10]])
    for n in ('bacteria', 'eukaryota'):
        copy(os.path.join(SRC, 'ports', 'busco', 'test_data', n, 'genome.fna'), os.path.join(res, 'examples', 'busco', n + '.fna'))
for d in ('main.py', 'studio'):
    s = os.path.join(SRC, 'app', d)
    if os.path.isdir(s):
        shutil.copytree(s, os.path.join(res, 'app', d), ignore=shutil.ignore_patterns('__pycache__'))
    else:
        copy(s, os.path.join(res, 'app', d))
copy(os.path.join(HERE, 'zlib', 'LICENSE'), os.path.join(res, 'licenses', 'zlib.txt'))
if ARCH == 'arm64':
    with open(os.path.join(HERE, 'include', 'sse2neon.h')) as f, open(os.path.join(res, 'licenses', 'sse2neon.txt'), 'w') as g:
        g.writelines(f.readlines()[:60])
copy(os.path.join(SRC, 'LICENSE'), os.path.join(res, 'licenses', 'AssemblyStudio-GPLv3.txt'))
copy(os.path.join(HERE, 'icon.icns'), os.path.join(res, 'icon.icns'))
copy(os.path.join(build, 'AssemblyStudio'), os.path.join(app, 'Contents', 'MacOS', 'AssemblyStudio'))
with open(os.path.join(app, 'Contents', 'Info.plist'), 'wb') as f:
    plistlib.dump({
        'CFBundleName': 'Assembly Studio', 'CFBundleDisplayName': 'Assembly Studio', 'CFBundleIdentifier': 'local.assembly-studio',
        'CFBundleExecutable': 'AssemblyStudio', 'CFBundleIconFile': 'icon.icns', 'CFBundlePackageType': 'APPL',
        'CFBundleShortVersionString': VERSION, 'CFBundleVersion': VERSION, 'CFBundleInfoDictionaryVersion': '6.0',
        'CFBundleDevelopmentRegion': 'en', 'CFBundleLocalizations': ['ko', 'en'], 'LSMinimumSystemVersion': '12.0',
        'LSArchitecturePriority': ['arm64' if ARCH == 'arm64' else 'x86_64'], **({'LSRequiresNativeExecution': True} if ARCH == 'arm64' else {}), 'LSApplicationCategoryType': 'public.app-category.education',
        'NSHighResolutionCapable': True, 'NSAppSleepDisabled': True, 'NSPrincipalClass': 'NSApplication'}, f)

for d, _, files in os.walk(app):
    for n in files:
        p = os.path.join(d, n)
        os.chmod(p, 0o755 if n == 'run_sepp' else 0o644)
        if is_macho(p):
            thin(p)
            os.chmod(p, 0o755)

# ad-hoc signature: Apple silicon runs nothing unsigned, and a sealed bundle can be allowed in System Settings
subprocess.check_call([rcodesign, 'sign', app], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
manuals = ['README-ko.txt', 'README-en.txt']
for n in manuals:
    copy(os.path.join(HERE, n if ARCH == 'arm64' else n.replace('README', 'README-intel')), os.path.join(out, n))
z = os.path.join(out, f'AssemblyStudio-{VERSION}-macos-{"arm64" if ARCH == "arm64" else "intel"}.zip')
if os.path.exists(z):
    os.unlink(z)
subprocess.check_call(['zip', '-q', '-r', '-X', '-y', z, 'AssemblyStudio.app', *manuals], cwd=out)
print(z, os.path.getsize(z))

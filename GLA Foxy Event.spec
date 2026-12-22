# -*- mode: python ; coding: utf-8 -*-

import os

tesseract_executable = os.environ.get(
    'TESSERACT_BUILD_EXE',
    r'C:\Program Files\Tesseract-OCR\tesseract.exe',
)
if not os.path.isfile(tesseract_executable):
    raise FileNotFoundError(
        'Tesseract is required to build the standalone app. Set '
        'TESSERACT_BUILD_EXE to its executable path.'
    )
tesseract_directory = os.path.dirname(tesseract_executable)
os.environ['PATH'] = tesseract_directory + os.pathsep + os.environ.get('PATH', '')

datas = [
    ('data\\icon.ico', 'data'),
    ('resources\\tessdata', 'resources\\tessdata'),
    ('data\\images', 'data\\images'),
    ('data\\icons', 'data\\icons'),
    (os.path.join(tesseract_directory, 'doc', 'LICENSE'), 'Tesseract-OCR\\doc'),
    (os.path.join(tesseract_directory, 'doc', 'AUTHORS'), 'Tesseract-OCR\\doc'),
    (os.path.join(tesseract_directory, 'doc', 'README.md'), 'Tesseract-OCR\\doc'),
]

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[(tesseract_executable, '.')],
    datas=datas,
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['numpy'],
    noarchive=False,
    optimize=2,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='GLA Foxy Event',
    icon='data\\icon.ico',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

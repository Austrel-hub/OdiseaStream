"""Construye el árbol del instalador desde el commit de la ejecución y paquetes verificados."""
import hashlib
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

here = Path(__file__).resolve().parent
root = here.parent
src = root
dst = root/'paquete'
py = Path(sys.base_prefix)
run = dst/'runtime'
deps = dst/'.deps'
lic = dst/'licencias'
ff = root/'ffmpeg'
dist = root/'dist'
assert sys.version_info[:2] == (3,13) and sys.maxsize>2**32
for d in (run, deps, lic, dist):
    d.mkdir(parents=True,exist_ok=True)

def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()

def check(path, expected):
    if sha(path) != expected.lower():
        raise ValueError(f'No coincide el SHA-256 de {path.name}')

# Verificar las correcciones validadas antes de empaquetar esta beta.
for line in (here/'beta3.sha256').read_text(encoding='ascii').splitlines():
    digest, name = line.split()
    check(src/name, digest)

for line in (ff/'checksums.txt').read_text().splitlines():
    digest, name = line.split()
    assert Path(name).name == name
    check(ff/name,digest)
for name in ('OdiseaStream.py','motor.py','verificacion.py','vlc_windows.py','crear_muestra.py',
             'probar_interfaz.py','probar_ts.py','probar_componentes.py','SECURITY.md','CHANGELOG.md'):
    shutil.copy2(src/name,dst)
for subdir, patterns in {'OS_Resource': ('*.py','null.ts'), 'pruebas': ('*.py',),
                         'docs': ('*.md','estabilidad.csv','estabilidad-beta2.csv','estabilidad-beta3.csv')}.items():
    (dst/subdir).mkdir()
    for pattern in patterns:
        for path in (src/subdir).glob(pattern):
            shutil.copy2(path, dst/subdir)
(dst/'windows').mkdir()
for name in ('beta2.sha256','beta3.sha256','README.md','validar.ps1'):
    shutil.copy2(here/name,dst/'windows')
shutil.copy2(src/'README.md',dst)
shutil.copy2(src/'CONTRIBUTING.md',dst)
shutil.copy2(here/'Inicio.txt',dst)
shutil.copy2(root/'OdiseaStream.exe',dst)
for name in ('python.exe','pythonw.exe','python3.dll','python313.dll','vcruntime140.dll','vcruntime140_1.dll'):
    shutil.copy2(py/name,run)
shutil.copy2(py/'LICENSE.txt',lic/'Python.txt')
# Dejar fuera pip, paquetes de usuario, pruebas, cachés y ficheros de configuración del agente.
for sub in ('DLLs','Lib','tcl'):
    shutil.copytree(py/sub,run/sub,ignore=shutil.ignore_patterns('site-packages','__pycache__','*.pyc',
                    '*.pdb','*.lib','test','tests','idlelib','ensurepip','venv','turtledemo','*.exe'))
(run/'python313._pth').write_text('.\nDLLs\nLib\n..\n..\\OS_Resource\n..\\pruebas\n..\\.deps\n',encoding='ascii')
wheel=next((root/'wheels').glob('python_vlc-*.whl'))
check(wheel,'1613451a31b692ec276296ceeae0c0ba82bfc2d094dabf9aceb70f58944a6320')
with zipfile.ZipFile(wheel) as z:
    (deps/'vlc.py').write_bytes(z.read('vlc.py'))
    (lic/'python-vlc.txt').write_bytes(z.read(next(n for n in z.namelist() if n.endswith('/COPYING'))))
version='vlc-3.0.24'
check(root/'vlc.zip','fcf30850371ad10c9373cc4f0f4501e7dee49e3e9ae9f20c72fb2661a1ca6323')
with zipfile.ZipFile(root/'vlc.zip') as z:
    for n in z.namelist():
        if n.startswith(version+'/plugins/') and n.endswith('.dll') or n in (version+'/libvlc.dll',version+'/libvlccore.dll'):
            z.extract(n,deps)
    (lic/'VLC.txt').write_bytes(z.read(version+'/COPYING.txt'))
assert len(list((deps/version/'plugins').rglob('*.dll'))) > 100
vsrc=dist/(version+'.tar.xz')
check(vsrc,(root/'vlc.sha256').read_text().split()[0])
binary=deps/'imageio_ffmpeg'/'binaries'/'ffmpeg-8.1.3.exe'
binary.parent.mkdir(parents=True)
shutil.copy2(ff/'ffmpeg.exe',binary)
for f in ('COPYING.LGPLv2.1','LICENSE.md'):
    shutil.copy2(ff/f,lic/('FFmpeg-'+f))
shutil.copy2(ff/'FFmpeg-n8.1.3.tar.gz',dist)
shutil.copy2(here/'ffmpeg.sh',lic)
(lic/'LEEME.txt').write_text(f"""OdiseaStream · Componentes externos
Python {sys.version.split()[0]} y Tcl/Tk · https://www.python.org/ · Python.txt y runtime/tcl
Enlace python-vlc 3.0.21203 · LGPL · https://pypi.org/project/python-vlc/ · código en .deps/vlc.py
VideoLAN VLC 3.0.24 · https://www.videolan.org/vlc/ · VLC.txt
FFmpeg 8.1.3 · LGPL 2.1 o posterior · https://ffmpeg.org/ · ejecutable independiente
Compilación con MinGW-w64 según ffmpeg.sh, sin modificar las fuentes originales.
Las fuentes de VLC y FFmpeg están en https://github.com/Austrel-hub/OdiseaStream/releases/tag/v0.1.0-beta.3
Se pueden sustituir los componentes compatibles en la instalación local.
""",encoding='utf8')
print('Python',sys.version.split()[0],wheel.name,sha(wheel),'FFmpeg',sha(binary))
import os
os.environ['PATH']=os.environ['SystemRoot']+'\\System32'
subprocess.run([run/'python.exe','-I','-B','-X','utf8','crear_muestra.py'],cwd=dst,check=True)
assert (dst/'Muestra_dual.ts').stat().st_size>1_000_000
(lic/'SHA256.txt').write_text(''.join(f'{sha(f)}  {f.relative_to(dst).as_posix()}\n'
    for f in sorted(dst.rglob('*')) if f.is_file()),encoding='utf8')

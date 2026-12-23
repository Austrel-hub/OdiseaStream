"""Genera el TS de dos minutos para el ensayo de cambios de programa en Windows."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event

base = Path(__file__).resolve().parent
sys.path.insert(0, str(base.parent))
import motor


def preparar():
    destino = base / 'medios' / 'doble1080' / 'doble1080.ts'
    if destino.exists():
        raise FileExistsError(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destino.parent) as tmp:
        fuentes = []
        for i, patron in enumerate(('testsrc2', 'smptebars')):
            ruta = Path(tmp) / f'video{i}.mp4'
            subprocess.run([
                motor.ffmpeg(), '-nostdin', '-loglevel', 'error', '-f', 'lavfi',
                '-i', f'{patron}=size=320x180:rate={25+5*i}', '-f', 'lavfi',
                '-i', 'anullsrc=r=48000:cl=stereo', '-t', '120', '-c:v', 'mpeg4',
                '-q:v', '3', '-c:a', 'aac', str(ruta)
            ], check=True, creationflags=motor.FLAGS)
            fuentes.append(motor.Source(
                str(ruta), f'Canal {i+1}', 'Prueba Full HD', 'Patrón sintético',
                video=2064+20*i, audio=2083+20*i, size='1920x1080',
                fps=str(25+5*i), kbps=11000+1000*i, ab=320000+64000*i
            ))
        final = motor.create(fuentes, 'OdiseaStream', Event(), lambda *_: None, engine='ffmpeg')
        if motor.inspect_ts(final)[0] != [59232, 59233]:
            raise RuntimeError('Servicios inesperados')
        final.rename(destino)
    print('TS doble Full HD', destino.stat().st_size, 'bytes')


if __name__ == '__main__':
    preparar()

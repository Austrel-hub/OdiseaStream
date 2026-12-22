"""Genera dos fuentes sintéticas distintas y un múltiplex de prueba local."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import shutil
import subprocess
import motor

def muestra(destino):
    if destino.exists():
        raise FileExistsError(destino)
    with TemporaryDirectory() as d:
        sources = []
        for i,pattern in enumerate(('testsrc2','smptebars')):
            src = Path(d)/f'fuente{i}.mp4'
            subprocess.run([motor.ffmpeg(),'-loglevel','error','-f','lavfi','-i',pattern+'=size=720x480:rate=25',
                            '-f','lavfi','-i','anullsrc=r=48000:cl=stereo','-t','6','-c:v','mpeg4','-q:v','3',
                            '-c:a','aac',str(src)],check=True,creationflags=motor.FLAGS)
            sources.append(motor.Source(str(src),'Canal '+str(i+1),('Movimiento','Barras de color')[i],
                                        'Prueba local de OdiseaStream',2064+20*i,2083+20*i,'720x480',kbps=4000))
        ts = motor.create(sources,'OdiseaStream',Event(),lambda p,m:None,engine='ffmpeg')
        assert motor.inspect_ts(ts)[0]==[59232,59233]
        shutil.copyfile(ts,destino)

if __name__=='__main__':
    muestra(motor.ROOT/'Muestra_dual.ts')

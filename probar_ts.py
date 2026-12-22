import tempfile,subprocess,threading,sys
from pathlib import Path
import motor
from OS_Resource.tablas import crc,build,NULO
assert crc(b'123456789')==0x0376e6e7
assert (motor.RES/'null.ts').read_bytes()==NULO
ff=motor.ffmpeg()
with tempfile.TemporaryDirectory(prefix='Prueba Odisea ') as folder:
    files=[]
    for j in range(2):
        path=Path(folder)/('Vídeo '+str(j)+'.mp4')
        subprocess.run([ff,'-loglevel','error','-f','lavfi','-i','testsrc2=size=320x240:rate=25','-f','lavfi','-i',f'sine=frequency={440+220*j}:sample_rate=48000','-t','1.5','-c:v','mpeg4','-c:a','aac',str(path)],check=True)
        files.append(motor.Source(str(path),'Canal '+str(j+1),'Evento '+str(j+1),'Prueba',2064+20*j,2083+20*j,'720x480',kbps=3000))
        ts=motor.create(files,'Odisea',threading.Event(),lambda p,m:print(p,m) if p!=None else None,engine='ffmpeg')
        ids,text=motor.inspect_ts(ts)
        print(ids,ts.stat().st_size)
        assert ids==[59232,59233][:j+1]
        assert 'SDT' in text and 'NIT' in text and 'EIT' in text
        for i in ids:
            r=subprocess.run([ff,'-loglevel','error','-xerror','-i',str(ts),'-map',f'0:p:{i}:v','-map',f'0:p:{i}:a','-f','null','-'],check=True)
        print('Decodificación correcta')

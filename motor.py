"""Conversión histórica y alternativa FFmpeg para equipos sin OpenCaster."""
import os
import re
from datetime import datetime, timezone, timedelta
from verificacion import verify, matches, fingerprint
from OS_Resource.tablas import clock_tables, timestamp
import sys
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from collections import deque, defaultdict
from OS_Resource.tablas import build, packets, NULO, validate, crc

ROOT = Path(__file__).resolve().parent
RES = ROOT / 'OS_Resource'
RATE = 29958294
TOOLS = 'esvideo2pes esaudio2pes pesvideo2ts pesaudio2ts tscbrmuxer tsstamp'.split()
FLAGS = getattr(subprocess,'CREATE_NO_WINDOW',0)

def ffmpeg():
    if shutil.which('ffmpeg'):
        return shutil.which('ffmpeg')
    local = list((ROOT/'.deps'/'imageio_ffmpeg'/'binaries').glob('ffmpeg-*'))
    if local and sys.platform=='win32':
        return str(local[0])
    try:
        from imageio_ffmpeg import get_ffmpeg_exe
        return get_ffmpeg_exe()
    except ImportError:
        raise RuntimeError('Instala FFmpeg antes de crear el TS.')

def channel(number):
    return f'{(473143 + (number-14)*6000)/1000:.3f}'

def tx_args(path, vals):
    exe = ROOT/('DtPlay.exe' if os.name=='nt' else 'DtPlay')
    program = str(exe) if exe.is_file() else shutil.which(exe.name)
    if not program:
        raise FileNotFoundError('Falta el ejecutable DtPlay junto a OdiseaStream.py o en PATH.')
    args = [program, str(Path(path).resolve())]
    for key in ('t','i','mf','m','r','mt','l'):
        args.extend(['-'+key,str(vals[key])])
    return args

@dataclass
class Source:
    path: str
    name: str
    event: str
    description: str
    video: int = 2064
    audio: int = 2083
    size: str = '1920x1080'
    fps: str = '25'
    aspect: str = '16:9'
    kbps: int = 8000
    ab: int = 128000
    fs: int = 48000
    pts: int = 3600
    loop: int = 0

    def service(self):
        return self.name,self.event,self.description,self.video,self.audio

    @property
    def video_rate(self):
        return self.kbps*1150

    @property
    def audio_rate(self):
        # OpenCaster 3.2.2 reserva 14 bytes PES y paquetes de 184 bytes útiles.
        payload = 144*self.ab//self.fs + 14
        packets = (payload+183)//184 + int(payload%184==183)
        return self.fs*packets*188*8//1152

    def video_opts(self):
        rate = str(self.kbps)+'k'
        return ['-c:v','mpeg2video','-s',self.size,'-r',self.fps,'-aspect',self.aspect,
                '-vf','yadif=deint=interlaced','-b:v',rate,'-minrate',rate,'-maxrate',rate,
                '-bf','2','-bufsize','1835008']

    def audio_opts(self):
        return ['-ac','2','-c:a','mp2','-b:a',str(self.ab),'-ar',str(self.fs)]

def _tstables(path):
    if shutil.which('tstables'):
        r = subprocess.run(['tstables',str(path)],capture_output=True,text=True,encoding='utf-8',errors='replace',
                           timeout=25,creationflags=FLAGS)
        if r.returncode == 0:
            text = r.stdout + r.stderr
            ids = sorted({int(x) for x in re.findall(r'\bprogram(?:_number)?\s*[:=]\s*(\d+)',text,re.I) if int(x)})
            if ids:
                return ids,text

def inspect_ts(path):
    notice = ''
    try:
        result = _tstables(path)
        if result:
            return result
    except (subprocess.TimeoutExpired,OSError) as exc:
        notice = 'TSDuck no disponible o sin respuesta. Se usa el lector local. '+str(exc)+'\n'
    # Lector limitado a TS de 188 bytes. Reconstruye secciones de varios paquetes.
    partial, sections, ids, pids = {},{},set(),{0,16,17,18,19,20}
    with open(path,'rb') as f:
        for _ in range(50000):
            b = f.read(188)
            if len(b)!=188 or b[0]!=71:
                break
            pid = ((b[1]&31)<<8)|b[2]
            if pid not in pids or not b[3]&16:
                continue
            pos = 5+b[4] if b[3]&32 else 4
            if pos>=188:
                continue
            if b[1]&64:
                pos += 1+b[pos]
                partial[pid] = b''
            if pid not in partial:
                continue
            data = partial[pid]+b[pos:]
            partial[pid] = data
            if len(data)<3:
                continue
            size = 3+(int.from_bytes(data[1:3],'big')&4095)
            if len(data)<size:
                continue
            del partial[pid]
            sec = data[:size]
            if not (pid==20 and sec[0]==112 and size==8) and (size<12 or crc(sec)):
                continue
            sections[pid,sec[0],sec[3:5] if pid!=20 else b'',sec[6] if pid!=20 else 0] = sec
            if pid==0 and sec[0]==0:
                for off in range(8,size-4,4):
                    sid = int.from_bytes(sec[off:off+2],'big')
                    if sid:
                        ids.add(sid)
                        pids.add(int.from_bytes(sec[off+2:off+4],'big')&8191)
    lines = [notice+'Lectura local parcial de paquetes de 188 bytes. Instala TSDuck para el volcado completo.']
    lines.extend('Program: '+str(s) for s in sorted(ids))
    for (pid,tag,key,_),sec in sorted(sections.items()):
        name = {0:'PAT',2:'PMT',64:'NIT',66:'SDT',78:'EIT',74:'BAT',112:'TDT',115:'TOT'}.get(tag,hex(tag))
        lines.append(f'{name} PID {pid} ID {int.from_bytes(key,"big")}\n{sec.hex(" ")}')
    return sorted(ids),'\n'.join(lines)

def pad_streams(streams,cancel):
    """tscbrmuxer termina al agotarse la primera entrada c:."""
    lengths = [(path, rate, path.stat().st_size) for path,rate in streams]
    for path,rate,size in lengths:
        if not size or size%188:
            raise ValueError('TS elemental incompleto: '+path.name)
        # Redondear hacia arriba y reservar dos paquetes para el planificador.
        count = max((n*rate+r*188-1)//(r*188) for _,r,n in lengths)+2-size//188
        with path.open('ab') as out:
            while count:
                if cancel.is_set():
                    raise InterruptedError('Conversión cancelada')
                block = min(count,4096)
                out.write(NULO*block)
                count -= block

def pcr_bytes(ticks):
    base,ext = divmod(ticks % ((1<<33)*300),300)
    return ((base<<15) | 0x7e00 | ext).to_bytes(6,'big')

def schedule(src,tables,epoch,cancel):
    """Alinear el evento de cada servicio con el último paquete de audio."""
    events = [key for key in tables if key.startswith('eit')]
    pmts = [tables[k][1] for k in tables if k.startswith('pmt')]
    if not events or len(events)!=len(pmts):
        return tables
    # En nuestras PMT, el segundo flujo es MP2 y no lleva descriptores.
    wanted = {int.from_bytes(p[18:20],'big')&8191:k for k,p in zip(events,pmts)}
    result = tables.copy()
    with open(src,'rb') as inp:
        pos = inp.seek(0,2)//188
        while wanted and pos:
            if cancel.is_set():
                raise InterruptedError('Conversión cancelada')
            n = min(8192,pos)
            pos -= n
            inp.seek(pos*188)
            data = inp.read(n*188)
            for i in range(n-1,-1,-1):
                off = i*188
                pid = (data[off+1]&31)*256+data[off+2]
                if pid not in wanted or not data[off+3]&16:
                    continue
                key = wanted.pop(pid)
                seconds = max(1,min(359999,round((pos+i+1)*1504/RATE)))
                duration = bytes.fromhex(f'{seconds//3600:02}{seconds//60%60:02}{seconds%60:02}')
                _,sec = tables[key]
                body = sec[:16]+timestamp(epoch)+duration+sec[24:-4]
                result[key] = 18,body+crc(body).to_bytes(4,'big')
                if not wanted:
                    break
    return result

def require_space(folder,required):
    """Comprobar las copias que faltan en el volumen de destino."""
    free = shutil.disk_usage(folder).free
    if free < required:
        raise OSError(f'Espacio insuficiente en {folder}. Se necesitan {required:,} bytes '
                      f'para terminar el TS y quedan {free:,} disponibles.')

def check_stamp_size(length,stamped):
    """tsstamp 3.2.2 puede escribir una vez más al recibir EOF."""
    if stamped.stat().st_size==length+188 and length>=188:
        with stamped.open('r+b') as f:
            f.seek(length-188)
            if f.read(188)==f.read(188):
                f.truncate(length)
    if stamped.stat().st_size!=length:
        raise ValueError('tsstamp cambió el número de paquetes del múltiplex.')

def insert_tables(src,dst,tables,cancel,clock_only=False):
    """Sustituye señalización FFmpeg en huecos nulos sin cambiar PCR ni tasa."""
    epoch = datetime.now(timezone.utc)
    tables = schedule(src,tables,epoch,cancel)
    pending = deque()
    anchors, last, counters = {}, {}, {}
    def clock(pid,index):
        start,ticks = anchors[pid]
        return pcr_bytes(ticks+((index-start)*188*8*27000000+RATE//2)//RATE)
    replace = {20,8191} if clock_only else {0,16,17,18,20,1031,1032,8191}
    if clock_only and any(pid==18 for pid,_ in tables.values()):
        replace.add(18)
    cc = defaultdict(int)
    step = RATE//(188*8*10)
    second = next_clock = 0
    with open(src,'rb') as inp, open(dst,'wb') as out:
        i = 0
        while True:
            chunk = inp.read(188*2048)
            if not chunk:
                break
            if cancel.is_set():
                raise InterruptedError('Conversión cancelada')
            if len(chunk)%188:
                raise ValueError('TS incompleto')
            buf = bytearray()
            for off in range(0,len(chunk),188):
                packet = chunk[off:off+188]
                if packet[0]!=71:
                    raise ValueError('Sincronismo TS incorrecto')
                if i==next_clock:
                    # Calcular desde el origen. Redondear cada intervalo a un
                    # número fijo de paquetes acaba repitiendo segundos UTC.
                    now = epoch + timedelta(seconds=second)
                    second += 1
                    next_clock = (second*RATE+1503)//1504
                    for pid,sec in clock_tables(now).values():
                        pending.extend(packets(pid,[sec]))
                if i%step==0:
                    for name in sorted(tables,key=lambda k:k!='pat'):
                        pid,sec = tables[name]
                        if pid==20 or (clock_only and pid!=18):
                            continue
                        if i%(step*5)==0 or pid in (0,1031,1032):
                            pending.extend(packets(pid,[sec]))
                pid = (packet[1]&31)*256+packet[2]
                if clock_only and pid not in replace:
                    # tsstamp puede dejar PCR sin ajustar si no hay inicio PES.
                    if packet[3]&32 and packet[4]>=7 and packet[5]&16:
                        if pid not in anchors:
                            ticks = (int.from_bytes(packet[6:11],'big')>>7)*300 + (int.from_bytes(packet[10:12],'big')&511)
                            anchors[pid] = i,ticks
                        last[pid] = i
                        packet = packet[:6]+clock(pid,i)+packet[12:]
                    if pid in anchors:
                        counters[pid] = packet[3]&15
                if pid in replace:
                    packet = NULO
                    if pending:
                        p = pending.popleft()
                        key = p[1]&31,p[2]
                        packet = p[:3]+bytes([16+cc[key]])+p[4:]
                        cc[key] = (cc[key]+1)%16
                    elif clock_only:
                        # Mantener PCR durante el relleno sin incrementar CC.
                        for video,prev in last.items():
                            if i-prev >= RATE*40//(1000*188*8):
                                packet = bytes([71,video>>8,video&255,32+counters[video],183,16])+clock(video,i)+b'\xff'*176
                                last[video] = i
                                break
                buf.extend(packet)
                i += 1
            out.write(buf)
        if not i or len(pending)>50:
            raise ValueError('Capacidad insuficiente para señalización')

def create(sources,network,cancel,notify,engine='auto',mhz=527.143,rc=20):
    validate([(s.video,s.audio) for s in sources])
    for s in sources:
        if not Path(s.path).is_file():
            raise ValueError('No existe '+s.path)
        if min(s.kbps,s.ab,s.fs)<=0 or s.pts<0:
            raise ValueError('Tasa o PTS incorrecto.')
    if sum(s.video_rate+s.audio_rate for s in sources)>RATE-200000:
        raise ValueError('Los programas superan la capacidad del múltiplex.')
    expected = {59232+i:(s.video,s.audio) for i,s in enumerate(sources)}
    tables = build(network,[s.service() for s in sources],rc=rc,mhz=mhz)
    exe = ffmpeg()
    video_pes = 'esvideo2pes' if shutil.which('esvideo2pes') else 'esvideompeg2pes'
    missing = [x for x in [video_pes,*TOOLS[1:]] if not shutil.which(x)]
    if engine=='auto':
        engine = 'ffmpeg' if missing else 'opencaster'
    if engine=='opencaster' and missing:
        raise RuntimeError('Faltan herramientas: '+', '.join(missing))
    if engine not in ('opencaster','ffmpeg'):
        raise ValueError('Motor desconocido')
    if engine=='ffmpeg' and any(s.loop or s.pts!=3600 for s in sources):
        raise ValueError('El bucle PES y el ajuste de PTS requieren OpenCaster.')
    if engine=='opencaster' and any(s.loop for s in sources):
        raise ValueError('El bucle PES no termina al escribir archivos. Usa Loop en Iniciar.')
    stem = '+'.join(Path(s.path).stem for s in sources)
    folder = Path(sources[0].path).resolve().parent/stem
    folder.mkdir(exist_ok=True)
    # Nunca truncar un trabajo anterior ni mezclar sus tablas con las nuevas.
    dst = folder
    if any(dst.iterdir()):
        import tempfile
        dst = Path(tempfile.mkdtemp(prefix='TS_',dir=folder))
    final = dst/(stem+'.ts')
    if final.name.lower() in ('pat.ts','nit.ts','eit.ts','sdt.ts','null.ts','semifinal.ts','pmt_sd.ts','pmt_sd_1.ts','pmt_sd_2.ts','eit1.ts','eit2.ts','audio1.ts','audio2.ts','bat.ts','tdt.ts','tot.ts','hora.ts','servicios.ts','sellado.ts','video1.ts','video2.ts'):
        final = dst/(stem+'_final.ts')
    tmp = dst/'salida.tmp'
    total = 6*len(sources)+4 if engine=='opencaster' else 4
    done = 0
    def step(msg):
        nonlocal done
        done += 1
        notify(round(100*done/total),msg)
    def run(cmd,output=None):
        if cancel.is_set():
            raise InterruptedError('Conversión cancelada')
        args = list(map(str,cmd))
        notify(None,'[CMD] '+subprocess.list2cmdline(args))
        with open(dst/'consola.log','ab') as log:
            out = open(dst/output,'wb') if output else log
            try:
                proc = subprocess.Popen(args,cwd=dst,stdout=out,stderr=log,creationflags=FLAGS)
                while proc.poll() is None:
                    if cancel.wait(.15):
                        proc.kill()
                        proc.wait()
                        raise InterruptedError('Conversión cancelada')
                out.flush()
                if proc.returncode or (output and not (dst/output).stat().st_size):
                    tail = (dst/'consola.log').read_bytes()[-1000:].decode(errors='replace')
                    raise RuntimeError(args[0]+' falló. '+tail)
            finally:
                if output:
                    out.close()
    notify(0,f'Motor {engine}. Carpeta {dst}')
    mux = ['tscbrmuxer']
    if engine=='opencaster':
        for j,s in enumerate(sources,1):
            a,v = f'audio{j}',f'video{j}'
            base = [exe,'-nostdin','-loglevel','error','-i',Path(s.path).resolve()]
            size = 144*s.ab//s.fs
            run(base+['-vn']+s.audio_opts()+['-f','mp2',a+'.mp2'])
            step(a+'.mp2')
            run(base+['-an']+s.video_opts()+['-f','mpeg2video',v+'.m2v'])
            step(v+'.m2v')
            # esvideompeg2pes 3.2.2 lee cuatro bytes y al llegar a EOF
            # deja tres sin escribir. Proteger el final del último cuadro.
            if video_pes=='esvideompeg2pes':
                with (dst/(v+'.m2v')).open('ab') as stream:
                    length = stream.tell()
                    stream.write(b'\0'*3)
                    stream.flush()
                    try:
                        run([video_pes,v+'.m2v'],v+'.pes')
                    finally:
                        stream.truncate(length)
            else:
                run([video_pes,v+'.m2v'],v+'.pes')
            step(v+'.pes')
            run(['esaudio2pes',a+'.mp2',1152,s.fs,size,-1,s.pts],a+'.pes')
            step(a+'.pes')
            run(['pesvideo2ts',s.video,s.fps,112,s.video_rate,s.loop,v+'.pes'],v+'.ts')
            step(v+'.ts')
            run(['pesaudio2ts',s.audio,1152,s.fs,size,s.loop,a+'.pes'],a+'.ts')
            step(a+'.ts')
    shutil.copyfile(RES/'null.ts',dst/'null.ts')
    step('Paquete nulo')
    a = sources[0]
    if len(sources)==1:
        args = ['generar_tablas_py2.py',network,a.name,a.audio,a.video,dst,a.event,a.description]
    else:
        b = sources[1]
        args = ['generar_tablas_dual.py',network,a.name,a.event,a.description,b.name,b.event,b.description,
                a.video,a.audio,b.video,b.audio,dst]
    run([sys.executable,RES/args[0],*args[1:],rc,'--mhz',mhz])
    step('Tablas PSI/SI')
    if engine=='opencaster':
        for name in ['pat']+[k for k in tables if k.startswith('pmt')]+['servicios','nit','eit']:
            unit = 15040 if name.startswith('p') else 3008
            mux.extend(['b:'+str(unit*((dst/(name+'.ts')).stat().st_size//188)),name+'.ts'])
        for j,s in enumerate(sources,1):
            mux.extend([f'c:{s.video_rate}',f'video{j}.ts',f'c:{s.audio_rate}',f'audio{j}.ts'])
        pad_streams([(dst/f'{kind}{j}.ts',rate) for j,s in enumerate(sources,1)
                     for kind,rate in [('video',s.video_rate),('audio',s.audio_rate)]],cancel)
        run(mux+[f'o:{RATE}','null.ts'],'semifinal.ts')
        step('Multiplexación CBR')
        stamped = dst/'sellado.ts'
        require_space(dst,2*(dst/'semifinal.ts').stat().st_size+188)
        run(['tsstamp','semifinal.ts',RATE],stamped)
        verify(stamped,expected,cancel)
        check_stamp_size((dst/'semifinal.ts').stat().st_size,stamped)
        insert_tables(stamped,tmp,tables,cancel,clock_only=True)
    else:
        cmd = [exe,'-nostdin','-loglevel','error']
        for s in sources:
            cmd.extend(['-i',Path(s.path).resolve()])
        for j,s in enumerate(sources):
            cmd.extend(['-map',f'{j}:v:0','-map',f'{j}:a:0','-streamid',f'{2*j}:{s.video}',
                        '-streamid',f'{2*j+1}:{s.audio}','-program',f'program_num={59232+j}:st={2*j}:st={2*j+1}'])
            for kind,opts in [('v',s.video_opts()),('a',s.audio_opts())]:
                for opt,val in zip(opts[::2],opts[1::2]):
                    opt = {'-vf':'-filter','-c:v':'-c','-c:a':'-c','-b:v':'-b','-b:a':'-b'}.get(opt,opt)
                    cmd.extend([f'{opt}:{kind}:{j}',val])
        if len(sources)>1:
            # Evitar la entrega tardía del último PES de la fuente corta.
            cmd.extend(['-max_interleave_delta',0,'-pes_payload_size',1])
        run(cmd+['-mpegts_pmt_start_pid',1031,'-mpegts_transport_stream_id',1851,'-muxrate',RATE,
                 '-f','mpegts','semifinal.ts'])
        step('Codificación y multiplexación')
        require_space(dst,(dst/'semifinal.ts').stat().st_size)
        insert_tables(dst/'semifinal.ts',tmp,tables,cancel)
    verify(tmp,expected,cancel)
    if cancel.is_set():
        raise InterruptedError('Conversión cancelada')
    tmp.rename(final)
    step('TS terminado')
    return final

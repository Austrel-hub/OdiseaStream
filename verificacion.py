"""Control previo a la publicación y a la salida RF de TS de 188 bytes."""
from dataclasses import dataclass
from pathlib import Path
from collections import defaultdict
from OS_Resource.tablas import crc

@dataclass(frozen=True)
class Revision:
    stamp: tuple
    ids: tuple
    bitrate: int

def fingerprint(path):
    s = Path(path).stat()
    return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns

def matches(path, revision):
    try:
        return bool(revision and fingerprint(path) == revision.stamp)
    except (OSError, TypeError):
        return False

def number(data, i):
    return int.from_bytes(data[i:i+2], 'big')

def streams(sec):
    end = len(sec)-4
    pos = 12 + (number(sec, 10) & 4095)
    video, audio = set(), set()
    while pos+5 <= end:
        typ, pid = sec[pos], number(sec, pos+1) & 8191
        if typ in (1, 2, 16, 27, 36):
            video.add(pid)
        if typ in (3, 4, 15, 17, 129, 135):
            audio.add(pid)
        pos += 5 + (number(sec, pos+3) & 4095)
    if pos != end or not video or not audio or video & audio:
        raise ValueError('PMT sin un par válido de video y audio.')
    return video,audio

def verify(path, expected=None, cancel=None):
    """Sincronismo en todo el archivo. PAT, PMT, PCR y PES en la ventana inicial."""
    stamp = fingerprint(path)
    if not stamp[2] or stamp[2] % 188:
        raise ValueError('Longitud incompatible con paquetes de 188 bytes.')
    programs, maps, fragments, counters = {}, {}, {}, {}
    clocks = defaultdict(list)
    media = set()
    part_numbers = set()
    last_part = None
    index = 0
    with open(path,'rb') as f:
        while True:
            if cancel and cancel.is_set():
                raise InterruptedError('Validación cancelada')
            chunk = f.read(188*8192)
            if not chunk:
                break
            if len(chunk)%188 or chunk[::188] != b'G'*(len(chunk)//188):
                raise ValueError('El archivo perdió el sincronismo TS.')
            if index >= 65536:
                continue
            for off in range(0,len(chunk),188):
                b = chunk[off:off+188]
                index += 1
                pid = number(b,1)&8191
                if b[1]&128 or not b[3]&48:
                    raise ValueError('Paquete dañado en el PID '+str(pid))
                if pid == 8191:
                    continue
                pos = 4
                if b[3]&32:
                    pos = 5+b[4]
                    if pos>188:
                        raise ValueError('Campo de adaptación truncado.')
                    if b[4]>=7 and b[5]&16:
                        base = int.from_bytes(b[6:11],'big')>>7
                        pcr = base*300 + (number(b,10)&511)
                        clocks[pid].append((index,pcr))
                if not b[3]&16 or pos>=188:
                    continue
                start = b[1]&64
                if start and b[pos:pos+3]==b'\x00\x00\x01' and pos+9<188:
                    data = pos+9+b[pos+8]
                    code = b[pos+3]
                    if data<188 and (0xc0<=code<=0xef or code==0xbd):
                        media.add(pid)
                if pid and pid not in programs.values():
                    continue
                if start:
                    pos += 1+b[pos]
                    fragments[pid] = b''
                elif pid not in fragments or (counters[pid]+1)%16 != b[3]&15:
                    fragments.pop(pid,None)
                    continue
                counters[pid] = b[3]&15
                sec = fragments[pid]+b[pos:]
                fragments[pid] = sec
                if len(sec)<3:
                    continue
                size = 3+(number(sec,1)&4095)
                if size>1024 or size<12:
                    fragments.pop(pid,None)
                    continue
                if len(sec)<size:
                    continue
                del fragments[pid]
                sec = sec[:size]
                if not sec[5]&1 or crc(sec):
                    continue
                if not pid and sec[0]==0 and (size-12)%4==0:
                    last_part = sec[7]
                    part_numbers.add(sec[6])
                    for i in range(8,size-4,4):
                        sid = number(sec,i)
                        if sid:
                            programs[sid] = number(sec,i+2)&8191
                elif sec[0]==2 and programs.get(number(sec,3))==pid:
                    maps[number(sec,3)] = sec
    if not programs or part_numbers!=set(range(last_part+1)):
        raise ValueError('Falta una PAT completa con programas y CRC válido.')
    if expected and set(programs)!=set(expected):
        raise ValueError('Servicios diferentes de los solicitados.')
    rates = []
    for sid in programs:
        if sid not in maps:
            raise ValueError(f'Falta la PMT del programa {sid}.')
        sec = maps[sid]
        vs,aus = streams(sec)
        if expected:
            v,a = expected[sid]
            if vs!={v} or aus!={a}:
                raise ValueError(f'PID inesperados en el servicio {sid}.')
        if not vs & media or not aus & media:
            raise ValueError(f'Faltan datos PES de audio o video en {sid}.')
        samples = clocks[number(sec,8)&8191]
        if len(samples)>=2:
            n = samples[-1][0]-samples[0][0]
            ticks = (samples[-1][1]-samples[0][1]) % ((1<<33)*300)
            if ticks:
                rates.append(round(n*188*8*27000000/ticks))
    if fingerprint(path)!=stamp:
        raise ValueError('Archivo modificado durante la comprobación.')
    return Revision(stamp,tuple(sorted(programs)),round(sum(rates)/len(rates)) if rates else 0)

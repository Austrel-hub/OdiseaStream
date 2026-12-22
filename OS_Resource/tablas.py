"""Secciones PSI/SI y empaquetado de 188 bytes. Sin dependencias externas."""
import struct
from pathlib import Path
from datetime import datetime, timezone
import unicodedata

TSID = 0x073B
NULO = b'\x47\x1f\xff\x10' + b'\xff' * 184

def u16(n):
    return struct.pack('>H', n)

def crc(data):
    value = 0xffffffff
    for b in data:
        value ^= b << 24
        for _ in range(8):
            value = ((value << 1) ^ (0x04c11db7 if value & 0x80000000 else 0)) & 0xffffffff
    return value

def field(data):
    if len(data) > 255:
        raise ValueError("Descriptor demasiado largo. Acorta los nombres o la descripción.")
    return bytes([len(data)]) + data

def desc(tag, data):
    return bytes([tag]) + field(data)

def loop(data):
    return u16(0xf000 | len(data)) + data

def section(tag, ident, data):
    body = u16(ident) + b'\xc1\x00\x00' + data
    if len(body) + 4 > 1021:
        raise ValueError("Sección demasiado larga")
    header = bytes([tag]) + u16((0xb000 if tag in (0, 2) else 0xf000) | (len(body)+4))
    packet = header + body
    return packet + struct.pack('>I', crc(packet))

def packets(pid, sections):
    cc = 0
    for sec in sections:
        payload = b'\x00' + sec
        start = 0x4000
        while payload:
            yield b'\x47' + u16(pid | start) + bytes([0x10 | cc]) + payload[:184].ljust(184, b'\xff')
            cc = (cc + 1) % 16
            payload, start = payload[184:], 0

def validate(pairs):
    if len(pairs) not in (1, 2):
        raise ValueError('Se requieren uno o dos programas')
    pids = [p for pair in pairs for p in pair]
    if len(pids) != len(set(pids)) or any(p in (1031,1032) or not 32 <= p < 8191 for p in pids):
        raise ValueError('PIDs no válidos. Usa PIDs distintos de 32 a 8190, excepto 1031 y 1032.')

def encode_label(text):
    """ISO-8859-15. El selector 0x0B identifica los textos extendidos."""
    normalized = unicodedata.normalize('NFC', text)
    if any(ord(c)<32 or 127<=ord(c)<160 for c in normalized):
        raise ValueError('No se permiten caracteres de control en la señalización.')
    try:
        data = normalized.encode('iso8859-15')
    except UnicodeEncodeError as exc:
        raise ValueError('El texto contiene caracteres fuera de ISO-8859-15: '
                         + normalized[exc.start:exc.end]) from exc
    return data if data.isascii() else bytes([11])+data

def timestamp(now):
    if now.tzinfo:
        now = now.astimezone(timezone.utc).replace(tzinfo=None)
    return u16((now.date()-datetime(1858,11,17).date()).days)+bytes.fromhex(now.strftime('%H%M%S'))

def clock_tables(now):
    # TDT y TOT comparten PID 20. UTC de generación + tiempo transcurrido.
    stamp = timestamp(now)
    tdt = bytes.fromhex('70 70 05') + stamp
    tot = bytes.fromhex('73 70 0b') + stamp + loop(b'')
    return dict(tdt=(20,tdt),tot=(20,tot+struct.pack('>I',crc(tot))))

def build(network, services, rc=20, mhz=527.143, now=None):
    """services contiene (canal, evento, descripción, PID video, PID audio)."""
    validate([s[3:] for s in services])
    net = encode_label(network.strip())
    if not 1 <= len(net) <= 63:
        raise ValueError('La red debe ocupar entre 1 y 63 bytes de señalización.')
    now = now or datetime.now(timezone.utc)
    start = timestamp(now)
    tables = {}
    pat = u16(0) + u16(0xe010)
    sdt = u16(TSID) + b'\xff'
    service_list = types = b''
    for i,(channel,event,description,v,a) in enumerate(services):
        sid, pmt = 0xe760+i, 1031+i
        name = encode_label(channel.strip())
        if not name or not event.strip():
            raise ValueError('Completa canal y programa.')
        service_list += u16(sid) + b'\x01'
        types += bytes([15+16*i,1]) + u16(sid)
        pat += u16(sid) + u16(0xe000 | pmt)
        streams = b''.join(bytes([typ])+u16(0xe000 | pid)+loop(b'') for typ,pid in [(2,v),(3,a)])
        label = 'pmt_sd' if len(services)==1 else 'pmt_sd_'+str(i+1)
        tables[label] = pmt, section(2,sid,u16(0xe000|v)+loop(b'')+streams)
        sd = desc(0x48,b'\x01'+field(name)+field(name))
        sdt += u16(sid)+b'\xfd'+u16(0x8000|len(sd))+sd
        short = desc(0x4d,b'spa'+field(encode_label(event))+field(encode_label(description)))
        event_data = u16(1)+start+b'\x00\x01\x00'+u16(0x8000|len(short))+short
        eit = section(0x4e,sid,u16(TSID)*2+b'\x00\x4e'+event_data)
        tables['eit' if len(services)==1 else 'eit'+str(i+1)] = 18,eit
    net_desc = desc(0x40,net)+desc(0xfe,b'\x03\x01')
    delivery = desc(0xfa, u16((1341<<4)|6)+u16(round(mhz*7)))
    info = desc(0xcd,bytes([rc,len(net)*4+len(services)])+net+types)
    transport = u16(TSID)*2+loop(desc(0x41,service_list)+delivery+desc(0xfb,b'')+info)
    tables['nit'] = 16,section(0x40,TSID,loop(net_desc)+loop(transport))
    tables['sdt'] = 17,section(0x42,TSID,sdt)
    tables['pat'] = 0,section(0,TSID,pat)
    bouquet = u16(TSID)*2 + loop(desc(0x41,service_list))
    tables['bat'] = 17,section(0x4a,TSID,loop(desc(0x47,net))+loop(bouquet))
    tables.update(clock_tables(now))
    return tables

def export(dst, network, services, rc=20, mhz=527.143):
    tables = build(network,services,rc,mhz)
    dst = Path(dst)
    dst.mkdir(exist_ok=True,parents=True)
    for name,(pid,sec) in tables.items():
        (dst/(name+'.sec')).write_bytes(sec)
        (dst/(name+'.ts')).write_bytes(b''.join(packets(pid,[sec])))
    for combined,keys in [('servicios',('sdt','bat')),('hora',('tdt','tot'))]:
        (dst/(combined+'.ts')).write_bytes(b''.join(packets(tables[keys[0]][0],[tables[k][1] for k in keys])))
    if len(services)==2:
        # Ambas EIT en el PID 18 con continuidad común.
        (dst/'eit.ts').write_bytes(b''.join(packets(18,[tables[k][1] for k in ('eit1','eit2')])))

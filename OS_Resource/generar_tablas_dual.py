#!/usr/bin/env python3
import argparse
from tablas import export

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    for key in 'red canal1 programa1 descripcion1 canal2 programa2 descripcion2 video1 audio1 video2 audio2 destino'.split():
        p.add_argument(key)
    p.add_argument('rc', type=int, nargs='?', default=20)
    p.add_argument('--mhz', type=float, default=527.143)
    a = p.parse_args()
    export(a.destino,a.red,[(a.canal1,a.programa1,a.descripcion1,int(a.video1),int(a.audio1)),
                            (a.canal2,a.programa2,a.descripcion2,int(a.video2),int(a.audio2))],a.rc,a.mhz)

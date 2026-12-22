#!/usr/bin/env python3
"""Nombre y orden de argumentos de OdiseaStream. Requiere Python 3."""
import argparse
from tablas import export

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    for key in 'red canal audio video destino programa descripcion'.split():
        p.add_argument(key)
    p.add_argument('rc', type=int, nargs='?', default=20)
    p.add_argument('--mhz', type=float, default=527.143)
    a = p.parse_args()
    export(a.destino,a.red,[(a.canal,a.programa,a.descripcion,int(a.video),int(a.audio))],a.rc,a.mhz)

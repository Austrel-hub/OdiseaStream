"""Pruebas de señalización y control. No se abre ninguna salida RF."""
import os
import subprocess
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch, Mock
from datetime import datetime
import motor
from OS_Resource.tablas import build, packets, crc, validate, NULO

class Pruebas(unittest.TestCase):
    def setUp(self):
        self.programs = [("Canal A","Evento 1","Descripción "*16,2064,2083),
                         ("Canal B","Evento 2","Descripción",2084,2103)]

    def test_espacio_de_salida(self):
        with patch('motor.shutil.disk_usage',return_value=Mock(free=1000)):
            motor.require_space(Path('.'),1000)
            with self.assertRaisesRegex(OSError,'Espacio insuficiente'):
                motor.require_space(Path('.'),1001)

    def test_horario_individual(self):
        tables = build('Odisea',self.programs)
        epoch = datetime(2026,1,1,23,59,58)
        with tempfile.TemporaryDirectory() as root:
            src = Path(root)/'ensayo.ts'
            with src.open('wb') as f:
                for duration,pid in [(90,2083),(120,2103)]:
                    f.seek((round(duration*motor.RATE/1504)-1)*188)
                    f.write(bytes([71,pid>>8,pid&255,16])+bytes(184))
            out = motor.schedule(src,tables,epoch,threading.Event())
            for k,duration in [('eit1','000130'),('eit2','000200')]:
                section = out[k][1]
                self.assertEqual(section[16:21],motor.timestamp(epoch))
                self.assertEqual(section[21:24].hex(),duration)
                self.assertEqual(crc(section),0)

    def test_ts_sin_duplicado_al_final(self):
        with tempfile.TemporaryDirectory() as root:
            stamped = Path(root)/'sellado.ts'
            stamped.write_bytes(NULO*3)
            motor.check_stamp_size(376,stamped)
            self.assertEqual(stamped.read_bytes(),NULO*2)
            stamped.write_bytes(NULO*2+bytes(188))
            with self.assertRaises(ValueError):
                motor.check_stamp_size(376,stamped)

    def test_estructura(self):
        data = build('Odisea',self.programs,rc=22,now=datetime(2025,10,16,12,0))
        self.assertEqual([data[k][0] for k in ['pat','nit','sdt','eit1','eit2','pmt_sd_1','pmt_sd_2']],
                         [0,16,17,18,18,1031,1032])
        for pid,sec in data.values():
            if sec[0]!=0x70:
                self.assertEqual(crc(sec),0)
            self.assertEqual((int.from_bytes(sec[1:3],'big')&4095)+3,len(sec))
            buf = list(packets(pid,[sec]))
            self.assertTrue(all(len(pkt)==188 and pkt[0]==71 for pkt in buf))
            self.assertEqual(b''.join([buf[0][5:]]+[p[4:] for p in buf[1:]])[:len(sec)],sec)
        self.assertIn(b'\x16\x1aOdisea',data['nit'][1])
        self.assertIn(b'\xe7\x60\xe4\x07\xe7\x61\xe4\x08',data['pat'][1])
        self.assertIn(b'\x02\xe8\x10\xf0\x00\x03\xe8\x23',data['pmt_sd_1'][1])
        self.assertEqual(data['eit2'][1][3:5],b'\xe7\x61')
        self.assertEqual(data['eit1'][1][14:16],b'\x00\x01')
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)/'Prueba.ts'
            with open(p,'wb') as f:
                for pid,sec in data.values():
                    f.writelines(packets(pid,[sec]))
            with patch('motor.shutil.which',return_value=None):
                ids,text = motor.inspect_ts(p)
            self.assertEqual(ids,[59232,59233])
            self.assertIn('EIT PID 18 ID 59232',text)

    def test_rechazar_conflictos(self):
        for invalid in [[(2064,2064)],[(1031,2083)],[(8191,2083)],[(0,1)],[(2064,2083),(2084,2083)]]:
            with self.assertRaises(ValueError):
                validate(invalid)

    def test_parametros_tx(self):
        self.assertEqual([motor.channel(i) for i in (14,23,69)],['473.143','527.143','803.143'])
        with patch('motor.shutil.which',return_value='DtPlay'):
            cmd=motor.tx_args('prueba especial.ts',dict(t=115,i=2,mf='527.143',m=188,r=31457280,mt='ISDBT',l=0))
        self.assertEqual(cmd[2:],'-t 115 -i 2 -mf 527.143 -m 188 -r 31457280 -mt ISDBT -l 0'.split())

    def test_tstables(self):
        with patch('motor.shutil.which',return_value='tstables'),patch('motor.subprocess.run') as run:
            run.return_value=subprocess.CompletedProcess([],0,'Program: 59233\nProgram: 59232\nProgram: 59232','')
            self.assertEqual(motor.inspect_ts('ejemplo.ts')[0],[59232,59233])

    def test_plan_opencaster_simulado(self):
        with tempfile.TemporaryDirectory() as folder:
            src = Path(folder)/'Fuente con espacios.mp4'
            src.touch()
            commands = []
            real = subprocess.Popen
            def fake(args,**kwargs):
                commands.append(args)
                if 'generar_tablas' in str(args):
                    return real(args,**kwargs)
                if args[0]=='ffmpeg':
                    (kwargs['cwd']/args[-1]).write_bytes(b'ES')
                else:
                    kwargs['stdout'].write(NULO)
                return Mock(returncode=0,poll=lambda:0)
            with patch('motor.subprocess.Popen',side_effect=fake),patch('motor.ffmpeg',return_value='ffmpeg'),patch('motor.shutil.which',return_value='ok'):
                with self.assertRaisesRegex(ValueError,'PAT'):
                    motor.create([motor.Source(str(src),'Canal','Programa','Desc')],'Red',
                                  threading.Event(),lambda *args:None,engine='opencaster')
            self.assertEqual(commands[5][1:6],['2083','1152','48000','384','0'])
            self.assertEqual(commands[-2][-2:],['o:29958294','null.ts'])
            self.assertEqual(commands[-1],['tsstamp','semifinal.ts','29958294'])
            self.assertFalse((Path(folder)/src.stem/(src.stem+'.ts')).exists())

if __name__=='__main__':
    unittest.main(verbosity=2)

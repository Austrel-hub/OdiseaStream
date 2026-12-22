"""Prueba local de Tk y VLC. No utiliza tarjeta ni ejecuta DtPlay."""
import time
import tempfile
from pathlib import Path
from unittest.mock import patch
import subprocess
from OdiseaStream import tk, ttk, VLCApp, motor, vlc, messagebox

def walk(w):
    for c in w.winfo_children():
        yield c
        yield from walk(c)

def button(w,label):
    return next(x for x in walk(w) if isinstance(x,ttk.Button) and x.cget('text')==label)

errors=[]
root=tk.Tk()
root.withdraw()
root.report_callback_exception=lambda t,v,tb:errors.append(str(v))
messagebox.showerror=lambda *a,**k:errors.append(str(a))
app=VLCApp(root)
assert app.player, 'No se cargó libVLC'
root.geometry('900x610+10000+10000')
root.deiconify()
root.update()
def wait_for(check,timeout=12):
    start=time.monotonic()
    while not check():
        root.update()
        assert not errors,errors
        assert time.monotonic()-start<timeout,'Tiempo agotado'
        time.sleep(.025)
    root.update()
    assert not errors,errors

try:
    app.toggle_logs()
    root.update()
    app.toggle_logs()
    root.update()
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'Prueba.mp4'
        subprocess.run([motor.ffmpeg(),'-loglevel','error','-f','lavfi','-i','testsrc2=size=320x240:rate=25',
                        '-f','lavfi','-i','anullsrc=channel_layout=stereo:sample_rate=48000','-t','4',
                        '-c:v','mpeg4','-c:a','aac',str(path)],check=True,creationflags=motor.FLAGS)
        app.open_path(path)
        app.crear_ts_dialog(str(path))
        root.update()
        win=next(x for x in walk(root) if isinstance(x,tk.Toplevel))
        nb=next(x for x in walk(win) if isinstance(x,ttk.Notebook))
        assert len(nb.tabs())==3
        button(win,'Siguiente').invoke()
        root.update()
        button(win,'Siguiente').invoke()
        root.update()
        button(win,'Generar TS').invoke()
        wait_for(lambda:app.cancel is None and len(app.program_list)==1,50)
        assert app.current_program_id==59232
        app.abrir_selector_programa()
        root.update()
        button(root,'Tablas PSI/SI').invoke()
        root.update()
        assert any(isinstance(w,tk.Text) and 'PAT' in w.get('1.0','end') for w in walk(root))
        button(root,'Cerrar').invoke()
        button(root,'Aplicar').invoke()
        app.reproducir_desde_inicio()
        wait_for(lambda:app.player.get_time()>100)
        print('VLC',vlc.libvlc_get_version(),app.player.get_time())
        app.detener()
        root.after(200,lambda:button(root,'Iniciar transmisión').invoke())
        vals=app._ask_tx_params()
        assert vals['mf']=='527.143'
        with patch.object(app,'_ask_tx_params',return_value=vals), patch.object(motor,'tx_args',return_value=['SIMULADO']):
            app.tx_iniciar()
            assert app._pending_tx_after_id
            app.detener()
            assert app.mode=='idle' and not app._pending_tx_after_id and not app.tx_process
        dual = motor.ROOT/'Muestra_dual.ts'
        if dual.is_file():
            app.open_path(dual)
            wait_for(lambda:len(app.program_list)==2)
            app.reproducir_desde_inicio()
            wait_for(lambda:app.player.get_time()>100)
            app.abrir_selector_programa()
            root.update()
            lb=next(x for x in walk(root) if isinstance(x,tk.Listbox))
            lb.selection_clear(0,'end')
            lb.selection_set(1)
            button(root,'Aplicar').invoke()
            wait_for(lambda:app.player.get_time()>900 and app.player.is_playing())
            assert 'Canal 2' in app.btn_prog.cget('text')
            assert app.current_program_id==59233
            assert app.player.video_get_track()==2084 and app.player.audio_get_track()==2103
            if app.instance is None:
                stats = vlc.MediaStats()
                def rendered():
                    app.player.stats(stats)
                    return stats.displayed_pictures > 0 and app.player.get_time() > 1900
                wait_for(rendered)
                print('Imágenes presentadas por el auxiliar de Windows',stats.displayed_pictures)
            else:
                wait_for(lambda:app.player.get_time()>1900 and app.player.has_vout())
                snap=Path(d)/'fotograma.png'
                assert app.player.video_take_snapshot(0,str(snap),320,0)==0
                wait_for(lambda:snap.exists() and snap.stat().st_size>100)
                print('Fotograma del segundo canal verificado')
            print('Cambio al servicio 59233',app.player.video_get_track(),app.player.audio_get_track())
            app.detener()
        if app.instance is not None:
            app.player.set_media(None)
        assert not errors,errors
        print('Interfaz, creación, selección, visor, reproducción y cancelación correctas')
finally:
    app.on_close()

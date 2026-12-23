"""Ejecutar desde Windows. La única salida TX es un proceso hijo de Python."""
import csv,ctypes as c,datetime as dt,json,os,sys,subprocess,time,traceback,statistics,hashlib
from pathlib import Path
from collections import Counter
base=Path(__file__).resolve().parent
project=base.parent
sys.path.insert(0,str(project))
clock=time.monotonic
def stamp():return dt.datetime.now().astimezone().isoformat(timespec='seconds')
def store(p,data):
    tmp=p.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    tmp.replace(p)
if sys.platform!='win32' or len(sys.argv)<3 or not __debug__:
    raise SystemExit('Windows · python pruebas/ensayo.py piloto nombre_sesion (sin -O)')
kernel=c.windll.kernel32
if sys.argv[1]=='simular':
    kernel.OpenProcess.restype=c.c_void_p
    parent=kernel.OpenProcess(0x100000,False,os.getppid())
    if not parent:sys.exit(90)
    print(stamp(),os.getpid(),sys.argv[2:],flush=True)
    if sys.argv[2]=='17':
        time.sleep(1)
        sys.exit(17)
    kernel.WaitForSingleObject(c.c_void_p(parent),0xffffffff)
    sys.exit(0)

def resources(handle=-1):
    # PROCESS_MEMORY_COUNTERS_EX en Windows de 64 bits
    class Mem(c.Structure):
        _fields_=[('cb',c.c_uint32),('faults',c.c_uint32)]+[(n,c.c_size_t) for n in 'peak rss pp p np n page peakpage private'.split()]
    proc=c.c_void_p(handle)
    m=Mem()
    handles=c.c_uint32()
    if not c.windll.psapi.GetProcessMemoryInfo(proc,c.byref(m),c.sizeof(m)):raise c.WinError()
    if not kernel.GetProcessHandleCount(proc,c.byref(handles)):raise c.WinError()
    return round(m.rss/2**20,2),round(m.private/2**20,2),handles.value,c.windll.user32.GetGuiResources(proc,0),c.windll.user32.GetGuiResources(proc,1)

duraciones={'piloto':18,'90min':5400,'120min':7200,'largo':10800}

def worker(d,modo):
    short=modo=='piloto'
    total=duraciones[modo]
    etapa=total//3
    pausa_reinicio=etapa//6
    import OdiseaStream as ui, motor
    from unittest.mock import patch
    ui.__file__=str(d/'OdiseaStream.py')
    motor.ROOT=d
    tk=ui.tk
    vlc=ui.vlc
    import vlc_windows
    original=vlc_windows.WindowsPlayer
    exits=[]
    class SilentPlayer(original):
        def _close_process(self,proc,reader):
            super()._close_process(proc,reader)
            exits.append(proc.returncode)
            with (d/'cierres.log').open('a',encoding='utf8') as f:
                print(stamp(), proc.pid, proc.returncode, self.loads if reader is not None else 0, file=f)
        def __init__(self,args,app):
            super().__init__([*args,'--aout=dummy','--stats'],app)
    vlc_windows.WindowsPlayer=SilentPlayer
    errors=[]
    root=tk.Tk()
    root.withdraw()
    root.report_callback_exception=lambda typ,val,tb: errors.append(''.join(traceback.format_exception(typ,val,tb)))
    ui.messagebox.showerror=lambda *a,**k:errors.append(str(a))
    app=ui.VLCApp(root)
    if app.player is None:
        # Registrar el problema de inicio antes de consultar el PID del auxiliar.
        try:
            root.update()
            detail=app.log_text.get('1.0','end').strip()
            raise RuntimeError(detail or 'No se pudo iniciar el reproductor de VLC')
        finally:
            app.on_close()
    root.geometry('920x640+12000+12000')
    root.deiconify()
    root.update()
    realargs=motor.tx_args
    counts=Counter()
    def event(msg):
        with open(d/'eventos.log','a',encoding='utf8') as f:print(stamp(),msg,file=f)
    approved=set()
    code=0
    def fake(path,params):
        with patch('motor.shutil.which',return_value='SIMULADO'):
            args=realargs(path,params)[1:]
        assert Path(args[0])==media and '-mt' in args and args[args.index('-mt')+1]=='ISDBT'
        cmd=[sys.executable,'-B','-u',str(Path(__file__).resolve()),'simular',str(code),*args]
        approved.add(subprocess.list2cmdline(cmd))
        return cmd
    motor.tx_args=fake
    def restrict(a,b):
        if a=='subprocess.Popen':
            cmd=b[1] if isinstance(b[1],str) else subprocess.list2cmdline(b[1])
            if cmd==subprocess.list2cmdline(vlc_windows.COMMAND) and b[0] in (None,sys.executable):return
            if b[0] not in (None,sys.executable) or cmd not in approved:
                raise RuntimeError('Ejecutable externo bloqueado en el ensayo')
            approved.remove(cmd)
    # Forzar el lector integrado. No llamar a ningún ejecutable de transmisión.
    motor._tstables=lambda path:None
    sys.addaudithook(restrict)
    app._ask_tx_params=lambda:dict(app.last_tx,loop=True)
    start=clock()
    active=0.
    beat=start
    max_gap=0.
    next_save=0
    phase='preparación'
    def child_cpu(proc):
        times = [c.c_uint64() for i in range(4)]
        if not kernel.GetProcessTimes(c.c_void_p(int(proc._handle)), *(c.byref(t) for t in times)):
            raise c.WinError()
        return (times[2].value+times[3].value)/1e7
    def cpu_seconds():
        spare=app.player.standby
        return time.process_time()+child_cpu(app.player.proc)+(child_cpu(spare) if spare else 0)
    last_cpu=(cpu_seconds(),start,app.player.proc.pid)
    status={'inicio':stamp(),'pid':os.getpid(),'objetivo_s':int(os.getenv('ENSAYO_CAMBIOS') or (total)),
            'version_VLC':vlc.libvlc_get_version().decode(),'auxiliar':hashlib.sha256((project/'vlc_windows.py').read_bytes()).hexdigest(),'codigo':hashlib.sha256((project/'OdiseaStream.py').read_bytes()).hexdigest()}
    def sample(force=False):
        nonlocal next_save,last_cpu
        now=clock()
        if now<next_save and not force:return
        next_save=now+(1 if short else 10)
        gui=resources()
        child=app.player.proc
        video=resources(int(child._handle))
        spare=app.player.standby
        pending=resources(int(spare._handle)) if spare else (0,0,0,0,0)
        assert not spare or (spare.poll() is None and spare.pid!=child.pid)
        assert gui[2]>0 and video[2]>0 and 0<=app.player.loads<=vlc_windows.LIMIT
        rss,private,handles,gdi,user=[round(x+y+z,2) for x,y,z in zip(gui,video,pending)]
        cpu=cpu_seconds()
        utilization=round(100*(cpu-last_cpu[0])/max(.01,now-last_cpu[1]),2)
        if child.pid!=last_cpu[2]:utilization=''
        last_cpu=(cpu,now,child.pid)
        stats=vlc.MediaStats()
        app.player.stats(stats)
        p=app.tx_process
        row=[stamp(),phase,round(active,2),app.mode,app.current_program_id,app.player.get_time(),app.player.video_get_track(),app.player.audio_get_track(),stats.decoded_video,stats.decoded_audio,stats.displayed_pictures,stats.lost_pictures,rss,private,handles,gdi,user,utilization,len(root.tk.call('after','info')),app.log_queue.qsize(),p.pid if p else 0,round(max_gap,3),gui[2],video[2],child.pid,app.player.loads,pending[2],pending[1],spare.pid if spare else 0]
        with open(d/'muestras.csv','a',newline='',encoding='utf8') as f:
            w=csv.writer(f,delimiter=';')
            if f.tell()==0:w.writerow('fecha fase activo_s modo programa tiempo_ms video audio dec_video dec_audio mostrados perdidos rss_MB privados_MB handles GDI USER CPU_nucleo timers cola pid_sim pausa_max_s gui vlc pid_vlc cargas_vlc espera privados_espera pid_espera'.split())
            w.writerow(row)
        status.update(estado='EN CURSO',fase=phase,actualizado=stamp(),activo_s=round(active,2),contadores=dict(counts),memoria_MB=private,pausa_max_s=round(max_gap,3))
        store(d/'estado.json',status)
    def tick():
        nonlocal beat,max_gap
        root.update()
        now=clock()
        max_gap=max(max_gap,now-beat)
        beat=now
        if errors:raise RuntimeError(errors[-1])
        if (d/'DETENER').exists():raise InterruptedError('Cancelado mediante archivo DETENER')
        sample()
        time.sleep(.04 if short else .08)
    def wait(test,seconds=35):
        end=clock()+seconds
        while not test():
            tick()
            if clock()>end:raise TimeoutError(f'{phase}, modo {app.mode}, tiempo {app.player.get_time()}, eventos {errors}')
    def stop():
        p=app.tx_process
        app.detener()
        assert app.mode=='idle' and not app.update_job and not app._pending_tx_after_id
        assert not p or p.poll() is not None
        counts['paradas']+=1
    def load(path):
        nonlocal media
        media=path.resolve()
        app.open_path(media)
        wait(lambda:app._ready_tx(),100)
        assert len(app.program_list)==2
        counts['cargas']+=1
        event('Carga '+media.name)
    def tracks():
        k=app.current_program_id-59232
        return app.player.video_get_track()==2064+20*k and app.player.audio_get_track()==2083+20*k
    def launch():
        app.tx_iniciar()
        assert app._pending_tx_after_id
        wait(lambda:app.mode=='tx')
        p=app.tx_process
        assert p.poll() is None
        app.tx_iniciar()
        assert p is app.tx_process and app._on_seek_start(None)=='break'
        counts['arranques']+=1
        event(f'TX simulada PID {p.pid}, código previsto {code}')
        return p
    def failtest():
        nonlocal code
        code=17
        p=launch()
        wait(lambda:app.mode=='idle')
        assert p.poll()==17 and app.tx_process is None
        code=0
        counts['fallos_inducidos_recuperados']+=1
        event('Salida 17 detectada y retorno a reposo')
    media=None
    small=project/'Muestra_dual.ts'
    clips=base/'medios'
    proc=None
    try:
        assert app.player
        load(small)
        app.reproducir_desde_inicio()
        wait(lambda:tracks() and app.player.get_time()>350)
        stop()
        app.tx_iniciar()
        assert app._pending_tx_after_id
        stop()
        t=clock()
        wait(lambda:clock()-t>2.3)
        assert not app.tx_process and not (d/'DtPlay.log').exists()
        counts['cancelaciones']+=1
        failtest()
        stages=[('piloto',small,18,6)] if short else [
            ('continuo',clips/'mixto'/'mixto.ts',etapa,0),
            ('cambios',clips/'doble1080'/'doble1080.ts',etapa,45),
            ('recuperación',clips/'doble720'/'doble720.ts',etapa,75)]
        if os.environ.get('ENSAYO_CAMBIOS'):
            stages=[('cambios',clips/'doble1080'/'doble1080.ts',int(os.environ['ENSAYO_CAMBIOS']),int(os.getenv('INTERVALO_CAMBIO','8')))]
        for phase,path,duration,interval in stages:
            load(path)
            goal=active+duration
            proc=launch()
            wait(lambda:tracks() and app.player.get_time()>100)
            moment=clock()
            change=moment+interval
            logs=moment+(3 if short else 90)
            restart=moment+pausa_reinicio
            prev=moment
            moved=moment
            last=-1
            loops=0
            frames=-1
            frame_time=moment
            next_frame=moment
            sample(True)
            while active<goal:
                tick()
                now=clock()
                if app.mode!='tx' or app.tx_process is not proc or proc.poll()!=None:raise RuntimeError('Proceso simulado interrumpido')
                if app.tx_loop_count>loops:
                    counts['bucles']+=app.tx_loop_count-loops
                    loops=app.tx_loop_count
                    event('Reinicio de VLC con el mismo proceso')
                    frames=-1
                position=app.player.get_time()
                if position>=0 and position!=last:
                    moved=now
                    last=position
                if now-moved>12:raise RuntimeError('VLC sin avance durante 12 s')
                if now>=next_frame:
                    next_frame=now+(.15 if short else 1)
                    stats=vlc.MediaStats()
                    app.player.stats(stats)
                    if stats.displayed_pictures>0 and stats.displayed_pictures!=frames and tracks():
                        frames=stats.displayed_pictures
                        frame_time=now
                    if now-frame_time>15:raise RuntimeError('Sin imágenes nuevas o PID incorrecto durante 15 s')
                if now-prev<2:active+=now-prev
                prev=now
                if now>=logs:
                    app.toggle_logs()
                    counts['panel']+=1
                    logs=now+(3 if short else 90)
                if interval and now>=change and goal-active>2 and frames>0 and app.seek_job is None:
                    target=59233 if app.current_program_id==59232 else 59232
                    before=clock()
                    app._aplicar_programa(target)
                    def ready():
                        if app.current_program_id!=target or app.seek_job is not None or not tracks():
                            return False
                        stats=vlc.MediaStats()
                        app.player.stats(stats)
                        return stats.displayed_pictures>0 and app.player.get_time()>0
                    wait(ready,15)
                    latency=clock()-before
                    if latency>15:raise TimeoutError('Cambio sin imagen confirmada en 15 s')
                    event(f'Imagen confirmada {target} en {latency:.3f} s')
                    if app.player.loads==1:
                        event(f'Primera carga del auxiliar {app.player.proc.pid}')
                    moved=frame_time=clock()
                    assert proc is app.tx_process
                    counts['cambios']+=1
                    event('Canal '+str(app.current_program_id))
                    change=clock()+interval
                    frames=-1
                    prev=clock()
                if phase=='recuperación' and now>=restart and goal-active>30:
                    stop()
                    failtest()
                    proc=launch()
                    wait(tracks)
                    counts['reinicios']+=1
                    loops=0
                    frames=-1
                    prev=moved=frame_time=clock()
                    restart=prev+pausa_reinicio
            sample(True)
            event(f'Etapa terminada {phase}, acumulado {active:.1f} s')
            if phase!=stages[-1][0]:stop()
        assert counts['cambios'] and counts['panel']
        if not os.environ.get('ENSAYO_CAMBIOS'):assert counts['bucles']
        if not short:assert counts['reinicios']>=4
    finally:
        try:sample(True)
        finally:app.on_close()
    assert app.player.proc is None and app.player.standby is None and exits and not any(exits),exits
    counts['cierres_vlc']=len(exits)
    assert proc and proc.poll() is not None and not errors
    log=d/'vlc.log'
    log.rename(d/'liberado.log')
    (d/'liberado.log').rename(log)
    status.update(estado='COMPLETADO',fin=stamp(),cierre_limpio=True,contadores=dict(counts))
    store(d/'estado.json',status)
    event('Cierre limpio comprobado')

if __name__=='__main__':
    if not sys.argv[2].isidentifier(): raise ValueError('Carpeta inválida')
    d=base/sys.argv[2]
    if sys.argv[1]=='worker':
        worker(d,sys.argv[3])
    else:
        if sys.argv[1] not in duraciones:
            raise SystemExit('Modos disponibles: piloto, 90min, 120min, largo')
        if sys.argv[1]!='piloto' and os.getenv('ENSAYO_CAMBIOS'):
            raise SystemExit('ENSAYO_CAMBIOS solo se admite en piloto')
        d.mkdir()
        from resumen import report
        store(d/'estado.json',{'estado':'INICIANDO','inicio':stamp()})
        try:
            with open(d/'consola.log','wb') as log:
                child=subprocess.Popen([sys.executable,'-B','-u','-X','utf8',str(Path(__file__).resolve()),'worker',d.name,sys.argv[1]],stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
                while child.poll() is None:
                    if time.time()-(d/'estado.json').stat().st_mtime>180:
                        child.kill()
                        child.wait()
                        raise RuntimeError('Interfaz sin respuesta durante más de 180 s')
                    time.sleep(2)
                if child.returncode:raise RuntimeError(f'Salida del ensayo {child.returncode}. Revisar consola.log')
        except Exception as e:
            status=json.loads((d/'estado.json').read_text(encoding='utf8'))
            status.update(estado='INTERRUMPIDO',motivo=str(e),fin=stamp())
            store(d/'estado.json',status)
            raise
        finally:
            if (d/'muestras.csv').exists():report(d)

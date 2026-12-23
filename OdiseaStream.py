#!/usr/bin/env python3
"""OdiseaStream · reconstrucción de la interfaz de octubre de 2025."""
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Dict, List, Optional
import motor

deps = motor.ROOT/'.deps'
if sys.platform == 'win32' and deps.exists():
    sys.path.insert(0,str(deps))
if sys.platform.startswith('linux'):
    import ctypes
    ctypes.CDLL('libX11.so.6').XInitThreads()
    os.environ.setdefault('LIBVLC_USE_XLIB','0')
if sys.platform=='win32':
    for dll in deps.glob('vlc-*/libvlc.dll'):
        dll_dir = os.add_dll_directory(str(dll.parent))
        os.environ['PYTHON_VLC_LIB_PATH'] = str(dll)
        os.environ['PYTHON_VLC_MODULE_PATH'] = str(dll.parent/'plugins')
        os.environ['VLC_PLUGIN_PATH'] = str(dll.parent/'plugins')
        break
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
try:
    import vlc
except Exception as e:
    vlc = None
    VLC_ERROR = str(e)



def _fmt_ms(ms: int) -> str:
    s = max(0, int(ms) // 1000)
    h, rem = divmod(s, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


class VLCApp:
    LOGS_PADY = 12

    def __init__(self, root):
        self.root = root
        self.root.title("OdiseaStream")

        # Registrar el hilo UI
        self._ui_thread = threading.current_thread()

        # Tamaño base (sin logs)
        BASE_W, BASE_H = 900, 610  # altura base 610 para que "Logs" no se corte
        self.root.geometry(f"{BASE_W}x{BASE_H}")
        self.base_min_w, self.base_min_h = 760, 520
        self.root.minsize(self.base_min_w, self.base_min_h)

        # --- Config y nivel de logs ---
        self.app_dir = os.path.abspath(os.path.dirname(__file__))
        self.log_path = os.path.join(self.app_dir, "vlc.log")
        self.log_file_pos = 0
        self.log_job = None
        self.logs_visible = False
        self.size_before_logs = None
        VERBOSE = int(os.getenv("VLC_VERBOSE", "2"))  # 0=err,1=warn,2=info,3=debug

        vlc_args = [f"--verbose={VERBOSE}",
                    "--file-logging", f"--logfile={self.log_path}", f"--log-verbose={VERBOSE}"]
        if sys.platform.startswith("linux"):
            vlc_args += ["--no-xlib", "--vout=xcb"]

        elif sys.platform=='win32':
            # Evitar que el decodificador D3D11 conserve superficies al cambiar de servicio.
            vlc_args += ["--avcodec-hw=none", "--avcodec-threads=1", "--no-avcodec-dr"]
        self.log_queue = queue.Queue()
        self.instance = None
        self.player = None
        self.events = None
        self.tx_loop_count = 0
        self._pending_tx_after_id = None
        self.seek_job = None
        self.generation = 0
        self.program_job = None
        self.loop_starting = False
        self.loop_ready_at = 0.0
        self.cancel = None
        self.scan = 0
        self.revision = None
        self.psi_text = ""
        self.last_tx = dict(t=115,i=2,mf="527.143",m=188,r=motor.RATE,mt="ISDBT",l=0,loop=False)
        self.engine = os.getenv("ODISEA_MOTOR","auto")
        try:
            if vlc is None:
                raise RuntimeError(VLC_ERROR)
            if sys.platform == 'win32':
                from vlc_windows import WindowsPlayer
                self.player = WindowsPlayer(vlc_args, self)
            else:
                self.instance = vlc.Instance(*vlc_args)
                if self.instance is None:
                    self.instance = vlc.Instance()
                self.player = self.instance.media_player_new()
                self.events = self.player.event_manager()
        except Exception as exc:
            if self.player is not None:
                self.player.release()
            if self.instance is not None:
                self.instance.release()
            self.instance = self.player = self.events = None
            self._log(f"Sin VLC: {exc}. Instala VLC y python-vlc.")

        # Estado
        self.current_media_path: Optional[str] = None
        self.duration_ms = 0
        self.update_job = None
        self.placeholder_visible = False

        # TS/Program
        self.current_program_id: Optional[int] = None  # program_number
        # Selección por ID de servicio, independiente del PID de video.
        self.program_list: List[Dict[str, Optional[int]]] = []

        # DtPlay
        self.tx_process: Optional[subprocess.Popen] = None
        self.tx_loop_enabled: bool = False  # << LOOP (UI) para coordinar SOLO el reproductor embebido

        # Flags previsualización/seek
        self.is_preview = False
        self.dragging_seek = False

        # Modo para el botón Detener: "idle" | "preview" | "tx"
        self.mode: str = "idle"

        # ====== Sistema de LOGS con cola y drenaje ======
        self._log_drain_job: Optional[str] = None
        self.MAX_LOG_CHARS = 300_000  # cota del Text
        self._current_log_chars = 0

        # ---- UI ----
        outer = ttk.Frame(root, padding=12)
        outer.pack(fill="both", expand=True)

        # Área principal (todo menos logs)
        self.main_area = ttk.Frame(outer)
        self.main_area.pack(fill="both", expand=True)

        # Barra superior
        topbar = ttk.Frame(self.main_area)
        topbar.pack(fill="x", pady=(0, 10))

        self.btn_abrir = ttk.Button(topbar, text="Abrir", command=self.abrir_archivo)
        self.btn_abrir.pack(side="left", padx=(0, 8))

        # Previsualizar
        self.btn_inicio = ttk.Button(topbar, text="Previsualizar",
                                     command=self.reproducir_desde_inicio, state="disabled")
        self.btn_inicio.pack(side="left", padx=(0, 8))

        # Iniciar (TX)
        self.btn_tx_start = ttk.Button(topbar, text="Iniciar", command=self.tx_iniciar, state="disabled")
        self.btn_tx_start.pack(side="left", padx=(0, 8))

        # Botón Detener (COMBINADO)
        self.btn_detener = ttk.Button(topbar, text="Detener",
                                      command=self.detener, state="disabled")
        self.btn_detener.pack(side="left", padx=(0, 8))

        # A la DERECHA: Programa y Crear TS
        self.btn_prog = ttk.Button(topbar, text="Programa (0): ---", command=self.abrir_selector_programa, state="disabled")
        self.btn_prog.pack(side="right", padx=(0, 0))
        self.btn_crear_ts = ttk.Button(topbar, text="Crear TS", command=self.crear_ts_dialog)
        self.btn_crear_ts.pack(side="right", padx=(0, 12))

        # --- Estado (archivo): debajo de los botones y sobre el reproductor ---
        estado = ttk.Frame(self.main_area)
        estado.pack(fill="x", pady=(0, 6))
        self.lbl_archivo = ttk.Label(estado, text="Sin archivo cargado", foreground="#555")
        self.lbl_archivo.pack(side="left")

        # Visor de video embebido
        self.video_frame = tk.Frame(self.main_area, bg="#000000", height=420)
        self.video_frame.pack(fill="both", expand=True, pady=(6, 10))
        self.placeholder = tk.Label(self.video_frame, text="Seleccione un archivo",
                                    fg="#AAAAAA", bg="#000000", font=("TkDefaultFont", 14))
        self._show_placeholder()
        if self.player:
            self._bind_player_to_widget()

        # Progreso + tiempo
        prog = ttk.Frame(self.main_area)
        prog.pack(fill="x", pady=(0, 6))
        self.lbl_time = ttk.Label(prog, text="00:00", width=7, anchor="w")
        self.lbl_time.pack(side="left")

        self.progress_var = tk.DoubleVar(value=0.0)
        self.progress = ttk.Scale(prog, from_=0, to=1000, orient="horizontal",
                                  variable=self.progress_var)
        self.progress.pack(side="left", fill="x", expand=True, padx=6)
        self.progress.bind("<Button-1>", self._on_seek_start, add=False)
        self.progress.bind("<B1-Motion>", self._on_seek_drag, add=False)
        self.progress.bind("<ButtonRelease-1>", self._on_seek_release, add=False)

        self.lbl_dur = ttk.Label(prog, text="00:00", width=7, anchor="e")
        self.lbl_dur.pack(side="right")

        # Volumen
        vol_frame = ttk.Frame(self.main_area)
        vol_frame.pack(fill="x", pady=(6, 0))
        ttk.Label(vol_frame, text="Volumen:").pack(side="left", padx=(0, 8))
        self.volumen = tk.IntVar(value=70)
        self.lbl_vol = ttk.Label(vol_frame, text=f"{self.volumen.get()}%")
        self.lbl_vol.pack(side="right", padx=(8, 0))
        self.scale_vol = ttk.Scale(vol_frame, from_=0, to=100, orient="horizontal")
        self.scale_vol.pack(side="left", fill="x", expand=True)
        self.scale_vol.set(self.volumen.get())
        self.scale_vol.configure(command=self._on_vol_change)

        # Barra inferior con botón Logs
        botbar = ttk.Frame(self.main_area)
        botbar.pack(fill="x", pady=(10, 0))
        self.btn_logs = ttk.Button(botbar, text="Logs ▸", command=self.toggle_logs)
        self.btn_logs.pack(side="right")

        # Panel de logs (hermano de main_area)
        self.log_frame = ttk.Frame(outer)
        top_logs = ttk.Frame(self.log_frame)
        top_logs.pack(fill="x")
        ttk.Label(top_logs, text="Registro (libVLC + app + herramientas)").pack(side="left")
        self.btn_clear = ttk.Button(top_logs, text="Limpiar", command=self.clear_logs)
        self.btn_clear.pack(side="right")
        body_logs = ttk.Frame(self.log_frame)
        body_logs.pack(fill="both", expand=True, pady=(6, 0))
        self.log_text = tk.Text(body_logs, height=12, wrap="none",
                                state="disabled", font=("TkFixedFont", 10))
        yscroll = ttk.Scrollbar(body_logs, orient="vertical", command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=yscroll.set)
        self.log_text.pack(side="left", fill="both", expand=True)
        yscroll.pack(side="right", fill="y")

        # Volumen inicial
        self._set_vlc_volume(self.volumen.get())




        if self.events:
            for typ, action in [(vlc.EventType.MediaPlayerPlaying, self._playing),
                                (vlc.EventType.MediaPlayerEndReached, self._ev_end_reached),
                                (vlc.EventType.MediaPlayerEncounteredError, self._play_error)]:
                self.events.event_attach(typ, lambda ev, fn=action: self.log_queue.put((fn,self.generation)))
        self.root.protocol('WM_DELETE_WINDOW',self.on_close)
        self._log('App iniciada.')
        if not self.player:
            self._show_placeholder('VLC no disponible. Consulta Logs.')
        self._drain()

    def _log(self,msg):
        self.log_queue.put('[APP] '+str(msg)+'\n')

    def _append_to_log_view(self,text):
        self.log_queue.put(text)

    def _drain(self):
        self._log_drain_job = self.root.after(65,self._drain)
        for _ in range(100):
            try:
                item = self.log_queue.get_nowait()
            except queue.Empty:
                break
            if isinstance(item,tuple):
                callback,*args = item
                callback(*args)
            else:
                self.log_text.configure(state='normal')
                self.log_text.insert('end',item)
                if int(self.log_text.count('1.0','end','chars')[0])>self.MAX_LOG_CHARS:
                    self.log_text.delete('1.0',f'end-{self.MAX_LOG_CHARS}c')
                self.log_text.see('end')
                self.log_text.configure(state='disabled')
        if self.tx_process is not None and self.tx_process.poll() is not None:
            self._log(f'DtPlay terminó con código {self.tx_process.returncode}')
            self.detener()

    def _playing(self,serial):
        if serial==self.generation and self.mode!='idle':
            self._hide_placeholder()
            self._set_vlc_volume(self.volumen.get())

    def _play_error(self,serial):
        if serial==self.generation and self.mode!='idle':
            self.detener()
            messagebox.showerror('VLC','No se pudo reproducir el medio. Revisa los registros.')

    def _ev_end_reached(self,serial):
        if serial!=self.generation or self.mode=='idle':
            return
        if self._pending_tx_after_id is not None:
            # Al finalizar antes del retardo, reiniciar junto con el proceso.
            self._ended_before_tx = True
            return
        if self.mode=='tx' and self.tx_loop_enabled:
            self.tx_loop_count += 1
            try:
                self._play(2000 if self.player.get_length()>2500 else 0)
                self.loop_starting = sys.platform == 'win32'
            except Exception as exc:
                self._log(exc)
                self.detener()
        else:
            self.detener()

    def _play(self,offset=0):
        self.generation += 1
        self.loop_starting = False
        if self.seek_job is not None:
            self.root.after_cancel(self.seek_job)
            self.seek_job = None
        self.player.stop()
        self._load_media(self.current_media_path,self.current_program_id)
        self._bind_player_to_widget()
        if self.player.play()==-1:
            raise RuntimeError('VLC no pudo iniciar la reproducción')
        if offset:
            generation = self.generation
            deadline = time.monotonic() + 30
            def position():
                self.seek_job = None
                if self.generation != generation or self.mode == 'idle':
                    return
                # Al renovar VLC, set_time durante la apertura puede perderse.
                if sys.platform == 'win32' and (not self.player.is_playing() or self.player.get_time() <= 0):
                    if time.monotonic() < deadline:
                        self.seek_job = self.root.after(100, position)
                    else:
                        self._log('VLC no confirmó el inicio para recuperar la posición.')
                    return
                dur = self.player.get_length()
                self.player.set_time(min(offset,dur-1) if dur>0 else offset)
                if self.loop_starting:
                    self.loop_ready_at = time.monotonic() + 1.5
            self.seek_job = self.root.after(150,position)
        self._start_update_loop()

    def reproducir_desde_inicio(self):
        if not self.current_media_path or not self.player or self.tx_process or self._pending_tx_after_id:
            return
        self._set_mode('preview')
        self.is_preview = True
        try:
            self._play()
        except Exception as exc:
            self.detener()
            messagebox.showerror('VLC',str(exc))

    def abrir_archivo(self):
        path = filedialog.askopenfilename(filetypes=[('Medios','*.ts *.mp4 *.avi *.mov *.mkv *.mp3 *.wav *.flac *.m4a'),('Todos','*')])
        if path:
            self.open_path(path)

    def open_path(self,path):
        self.detener()
        self.revision = None
        self.current_media_path = str(path)
        self.lbl_archivo.config(text=Path(path).name)
        self._show_placeholder(Path(path).name)
        self.program_list = []
        self.current_program_id = None
        self.psi_text = ''
        self.scan += 1
        self._set_mode('idle')
        self._update_prog_button()
        self._log(f'Abrir medio: {path}')
        if self.current_media_path.lower().endswith('.ts'):
            self._scan_ts_programs()
        if not self.player:
            self.btn_inicio.config(state='disabled')
            self.btn_tx_start.config(state='disabled')
            self._log('Reproducción no disponible. Instala VLC y python-vlc.')

    def _ready_tx(self):
        return bool(self.player and self.current_media_path and self.current_media_path.lower().endswith('.ts')
                    and self.revision and self.revision.ids and self.program_list
                    and motor.matches(self.current_media_path,self.revision))

    def _scan_ts_programs(self,refresh=None):
        self.revision = None
        self.btn_tx_start.config(state='disabled')
        self.scan += 1
        serial,path = self.scan,self.current_media_path
        self.psi_text = ''
        self.program_list = []
        self.btn_prog.config(state='disabled',text='Programa (…)')

        def complete(ids,text,revision):
            if self.scan!=serial:
                return
            self.revision = revision
            if revision:
                self.last_tx['r'] = revision.bitrate or motor.RATE
                if revision.bitrate:
                    self._log(f'Tasa estimada por PCR: {revision.bitrate} bit/s')
                else:
                    self._log('Sin estimación PCR. Verifica manualmente la tasa antes de iniciar.')
            else:
                self._log(text)
            self.program_list = [{'program':p} for p in ids]
            if self.mode=='idle' and self.current_program_id not in ids:
                self.current_program_id = ids[0] if ids else None
            self.psi_text = text
            try:
                (motor.ROOT/'psi_si_output.txt').write_text(text,encoding='utf8')
            except OSError as exc:
                self._log(exc)
            self._update_prog_button()
            if self._ready_tx() and not self.tx_process and not self._pending_tx_after_id:
                self.btn_tx_start.config(state='normal')
            if refresh:
                refresh()

        def worker():
            try:
                signature = motor.fingerprint(path)
                ids,text = motor.inspect_ts(path)
                try:
                    revision = motor.verify(path)
                    if signature != revision.stamp or sorted(ids) != list(revision.ids):
                        raise ValueError('El archivo o sus programas cambiaron durante el análisis.')
                except (ValueError,OSError) as exc:
                    revision = None
                    text = f'TX bloqueada: {exc}\n{text}'
            except Exception as exc:
                ids,text,revision = [],str(exc),None
                self._log(exc)
            self.log_queue.put((complete,ids,text,revision))
        threading.Thread(target=worker,daemon=True).start()

    def _aplicar_programa(self,program_id):
        if program_id is None:
            return
        if self.program_job is not None:
            self.root.after_cancel(self.program_job)
            self.program_job = None
        if self.mode == 'tx' and self.loop_starting:
            # Agrupar las peticiones mientras VLC recupera el bucle.
            if self.seek_job is not None or time.monotonic() < self.loop_ready_at:
                def resume():
                    self.program_job = None
                    self._aplicar_programa(program_id)
                self.program_job = self.root.after(100, resume)
                return
        self.current_program_id = program_id
        self._update_prog_button()
        if self.player and self.mode!='idle':
            try:
                self._play(max(0,self.player.get_time())+1000)
            except Exception as exc:
                self.detener()
                messagebox.showerror('Programa',str(exc))

    def _ask_tx_params(self):
        win = tk.Toplevel(self.root)
        win.title('Iniciar transmisión')
        win.transient(self.root)
        win.resizable(False,False)
        box = ttk.Frame(win,padding=14)
        box.pack()
        entries = {}
        result = {}
        labels = ['Tipo de tarjeta (-t)','Puerto de salida (-i)','Frecuencia (MHz) (-mf)',
                  'Tamaño de paquete (-m)','Bitrate TS (bps) (-r)','Modulación (-mt)','Repeticiones (-l, 0 = infinito)']
        for row,(key,label) in enumerate(zip(('t','i','mf','m','r','mt','l'),labels)):
            ttk.Label(box,text=label).grid(row=row,column=0,sticky='w',pady=4,padx=(0,12))
            val = str(self.last_tx[key])
            if key=='mf':
                values = [f'Canal {i} ({motor.channel(i)})' for i in range(14,70)]
                widget = ttk.Combobox(box,state='readonly',values=values,width=23)
                widget.current(next(i for i,s in enumerate(values) if '('+val+')' in s))
            else:
                widget = ttk.Entry(box,width=25)
                widget.insert(0,val)
            widget.grid(row=row,column=1,sticky='ew')
            entries[key] = widget
        repeat = tk.BooleanVar(value=self.last_tx['loop'])
        ttk.Checkbutton(box,text='Loop del reproductor',variable=repeat).grid(row=7,columnspan=2,sticky='w',pady=10)

        def apply():
            try:
                vals = {k:int(entries[k].get()) for k in ('t','i','m','r','l')}
                if min(vals.values())<0 or not vals['m'] or not vals['r'] or not entries['mt'].get().strip():
                    raise ValueError()
            except ValueError:
                messagebox.showerror('Parámetros','Revisa los valores de transmisión.',parent=win)
                return
            vals.update(loop=repeat.get(),mf=motor.channel(entries['mf'].current()+14),mt=entries['mt'].get().strip())
            rate = self.revision.bitrate if self.revision else 0
            if rate and vals['r'] != rate and not messagebox.askyesno(
                    'Tasa diferente',f'El TS mide {rate} bit/s. ¿Usar {vals["r"]} bit/s en DtPlay?',parent=win):
                return
            result.update(vals)
            self.last_tx = vals
            win.destroy()

        ttk.Button(box,text='Cancelar',command=win.destroy).grid(row=8,column=0,sticky='e')
        ttk.Button(box,text='Iniciar transmisión',command=apply).grid(row=8,column=1,sticky='e')
        win.grab_set()
        win.wait_window()
        return result

    def tx_iniciar(self):
        if self.tx_process or self._pending_tx_after_id or not self.current_media_path or not self.current_media_path.lower().endswith('.ts'):
            return
        if not self._ready_tx():
            self.btn_tx_start.config(state='disabled')
            self._log('TX bloqueada. Abre o re-escanea un TS validado.')
            return
        vals = self._ask_tx_params()
        if not vals:
            return
        try:
            if not self._ready_tx():
                raise ValueError('El TS ha cambiado. Re-escanea antes de transmitir.')
            cmd = motor.tx_args(self.current_media_path,vals)
            self.detener()
            self._ended_before_tx = False
            self.tx_loop_enabled = vals['loop']
            self._set_mode('preview')
            self._play()
        except Exception as exc:
            self.detener()
            messagebox.showerror('Iniciar',str(exc))
            return
        self.busy(True)
        self._log('Monitor iniciado. DtPlay se iniciará en dos segundos.')

        def launch():
            self._pending_tx_after_id = None
            try:
                if not self._ready_tx():
                    raise OSError('El archivo cambió durante la espera. Vuelve a abrirlo.')
                if self._ended_before_tx or (self.player.ended() if self.instance is None else self.player.get_state() == vlc.State.Ended):
                    self._play()
                with open(motor.ROOT/'DtPlay.log','ab') as log:
                    self.tx_process = subprocess.Popen(cmd,cwd=self.app_dir,stdout=log,stderr=log,creationflags=motor.FLAGS)
                self._set_mode('tx')
                self._log('[TX] '+subprocess.list2cmdline(cmd))
            except (OSError,RuntimeError) as exc:
                self.detener()
                messagebox.showerror('DtPlay',str(exc))
        self._pending_tx_after_id = self.root.after(2000,launch)

    def busy(self,value):
        for btn in (self.btn_abrir,self.btn_crear_ts):
            btn.config(state='disabled' if value else 'normal')
        if value:
            self.btn_tx_start.config(state='disabled')
            self.btn_inicio.config(state='disabled')

    def detener(self):
        self.generation += 1
        self.loop_starting = False
        for attr in ('_pending_tx_after_id','update_job','seek_job','program_job'):
            job = getattr(self,attr)
            if job is not None:
                self.root.after_cancel(job)
                setattr(self,attr,None)
        proc = self.tx_process
        if proc is not None:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
            self.tx_process = None
        if self.player:
            self.player.stop()
        self.tx_loop_count = 0
        self.duration_ms = 0
        self.lbl_time.config(text='00:00')
        self.lbl_dur.config(text='00:00')
        self.progress_var.set(0)
        self._reset_seek_state()
        self._show_placeholder()
        self.busy(False)
        self._set_mode('idle')
        if not self.player:
            self.btn_inicio.config(state='disabled')
            self.btn_tx_start.config(state='disabled')

    def on_close(self):
        if self.cancel:
            self.cancel.set()
            self.root.after(100,self.on_close)
            return
        self.detener()
        self._stop_tail()
        self.root.after_cancel(self._log_drain_job)
        if self.player:
            if self.instance is not None:
                self.player.set_media(None)
            self.player.release()
            if self.instance is not None:
                self.instance.release()
        self.root.destroy()


    def _load_media(self, path: str, program_id: Optional[int]):
        if self.instance is None:
            self.player.load(path, program_id, self.generation)
            if program_id is not None:
                self._log(f"Forzando programa TS: {program_id}")
            return
        media = self.instance.media_new(path)
        if program_id is not None:
            media.add_option(f":program={int(program_id)}")
            self._log(f"Forzando programa TS: {program_id}")
        try:
            self.player.set_media(media)
        finally:
            media.release()

    def _bind_player_to_widget(self):
        self.root.update_idletasks()
        wid = self.video_frame.winfo_id()
        try:
            if sys.platform.startswith("linux"):
                self.player.set_xwindow(wid)
            elif sys.platform.startswith("win"):
                self.player.set_hwnd(wid)
            elif sys.platform == "darwin":
                self.player.set_nsobject(wid)
        except Exception as e:
            self._log(f"No se pudo vincular el área de video: {e}")

    def _hide_placeholder(self):
        if getattr(self, "placeholder_visible", False):
            self.placeholder.place_forget()
            self.placeholder_visible = False

    def _show_placeholder(self, text: Optional[str] = None):
        if text is not None:
            self.placeholder.config(text=text)
        if not getattr(self, "placeholder_visible", False):
            self.placeholder.place(relx=0.5, rely=0.5, anchor="center")
            self.placeholder_visible = True

    def _set_mode(self, mode: str):
        self.mode = mode  # "idle" | "preview" | "tx"
        if mode == "idle":
            self.btn_detener.config(state="disabled")
            self.btn_inicio.config(state="normal" if self.current_media_path else "disabled")
            ts_ok = self._ready_tx()
            self.btn_tx_start.config(state="normal" if ts_ok else "disabled")
        elif mode == "preview":
            self.btn_detener.config(state="normal")
            self.btn_inicio.config(state="normal")
            ts_ok = self._ready_tx()
            self.btn_tx_start.config(state="normal" if ts_ok else "disabled")
        elif mode == "tx":
            self.btn_detener.config(state="normal")
            self.btn_inicio.config(state="disabled")
            self.btn_tx_start.config(state="disabled")

    def _reset_seek_state(self):
        self.is_preview = False
        self.dragging_seek = False

    # --- Volumen ---

    def _on_vol_change(self, _val):
        vol = int(float(_val))
        self.volumen.set(vol)
        self.lbl_vol.config(text=f"{vol}%")
        self._set_vlc_volume(vol)

    def _set_vlc_volume(self, vol):
        try:
            self.player.audio_set_volume(int(vol))
        except Exception:
            pass

    # ---------- Seek interactivo (solo en previsualización) ----------

    def _seek_value_to_ms(self, val: float) -> int:
        try:
            pos = max(0.0, min(1.0, float(val) / 1000.0))
        except Exception:
            pos = 0.0
        dur = self.duration_ms if (self.duration_ms and self.duration_ms > 0) else self.player.get_length()
        if dur is None or dur <= 0:
            return 0
        return int(pos * dur)

    def _on_seek_start(self, _event):
        if not self.is_preview:
            return "break"
        if self.duration_ms and self.duration_ms > 0:
            self.dragging_seek = True

    def _on_seek_drag(self, _event):
        if not self.is_preview:
            return "break"
        if self.dragging_seek and self.duration_ms > 0:
            ms = self._seek_value_to_ms(self.progress_var.get())
            self.lbl_time.config(text=_fmt_ms(ms))

    def _on_seek_release(self, _event):
        if not self.is_preview:
            return "break"
        if not self.dragging_seek:
            return
        self.dragging_seek = False
        if self.duration_ms and self.duration_ms > 0:
            target = self._seek_value_to_ms(self.progress_var.get())
            try:
                self.player.set_time(target)
            except Exception:
                pass

    # --- Progreso (actualización periódica) ---

    def _start_update_loop(self):
        if self.update_job is not None:
            self.root.after_cancel(self.update_job)
        self._update_ui()

    def _update_ui(self):
        length = self.player.get_length()
        if length and length > 0 and length != self.duration_ms:
            self.duration_ms = length
            self.lbl_dur.config(text=_fmt_ms(length))

        cur = self.player.get_time()
        if cur is None or cur < 0:
            cur = 0
        self.lbl_time.config(text=_fmt_ms(cur))

        if self.duration_ms > 0:
            pos = max(0.0, min(1.0, cur / self.duration_ms))
            if not self.dragging_seek:
                self.progress_var.set(pos * 1000.0)
        else:
            pos = self.player.get_position()
            if pos is not None and pos >= 0 and not self.dragging_seek:
                self.progress_var.set(pos * 1000.0)
            else:
                if not self.dragging_seek:
                    self.progress_var.set(0.0)

        self.update_job = self.root.after(200, self._update_ui)

    # --- Panel de logs ---

    def toggle_logs(self):
        if self.logs_visible:
            # Ocultar logs
            self._stop_tail()
            self.log_frame.pack_forget()
            self.logs_visible = False
            self.btn_logs.config(text="Logs ▸")
            # Restaurar tamaño anterior (si lo teníamos)
            if self.size_before_logs:
                w, h = self.size_before_logs
                self.root.geometry(f"{w}x{h}")
                self.root.minsize(self.base_min_w, self.base_min_h)
            self.size_before_logs = None
        else:
            # Guardar tamaño actual y empacar logs primero
            self.size_before_logs = (self.root.winfo_width(), self.root.winfo_height())
            self.log_frame.pack(fill="both", expand=False, pady=(self.LOGS_PADY, 0))
            self.root.update_idletasks()  # Calcula alturas reales

            # Medir y crecer ventana sin cortar el botbar
            logs_h = self.log_frame.winfo_reqheight() + self.LOGS_PADY
            w, h = self.size_before_logs
            self.root.geometry(f"{w}x{h + logs_h}")

            self.logs_visible = True
            self.btn_logs.config(text="Logs ▾")
            self._start_tail()
            # Ajustar minsize para que no se corte al redimensionar
            self.root.minsize(self.base_min_w, self.base_min_h + logs_h)

    def _start_tail(self):
        try:
            with open(self.log_path, "r", encoding="utf-8", errors="replace") as f:
                f.seek(0, os.SEEK_END)
                self.log_file_pos = f.tell()
        except FileNotFoundError:
            self.log_file_pos = 0
        self._poll_logs()

    def _stop_tail(self):
        if self.log_job is not None:
            try:
                self.root.after_cancel(self.log_job)
            except Exception:
                pass
            self.log_job = None

    def _poll_logs(self):
        data = ""
        try:
            if os.path.getsize(self.log_path) < self.log_file_pos:
                self.log_file_pos = 0
            with open(self.log_path, "r", encoding="utf-8", errors="replace") as f:
                f.seek(self.log_file_pos)
                data = f.read()
                self.log_file_pos = f.tell()
        except FileNotFoundError:
            pass

        if data:
            self._append_to_log_view(data)

        if self.logs_visible:
            self.log_job = self.root.after(400, self._poll_logs)

    def clear_logs(self):
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")

    # ====== Programa (MPEG-TS) ======

    def _update_prog_button(self):
        """Actualiza texto y estado del botón Programa según contexto (ocultando ID al usuario)."""
        ts_loaded = bool(self.current_media_path and self.current_media_path.lower().endswith(".ts"))
        count = len(self.program_list) if ts_loaded else 0

        if not ts_loaded:
            self.btn_prog.config(text="Programa (0): ---", state="disabled")
            return

        self.btn_prog.config(state="normal")

        if self.current_program_id is None:
            # Si hay programas detectados pero no se ha fijado uno, mostrar sólo el conteo
            self.btn_prog.config(text=f"Programa ({count}): ---")
        else:
            # Buscar el índice (Canal N) del ID actual y mostrar sólo "Canal N"
            idx = None
            for i, d in enumerate(self.program_list):
                if d["program"] == self.current_program_id:
                    idx = i + 1
                    break
            if idx is None:
                self.btn_prog.config(text=f"Programa ({count}): ---")
            else:
                self.btn_prog.config(text=f"Programa ({count}): Canal {idx}")

    def abrir_selector_programa(self):
        # Botón ya viene bloqueado si no hay TS; por seguridad, revalidamos
        if not self.current_media_path or not self.current_media_path.lower().endswith(".ts"):
            messagebox.showinfo("Programa", "Abre primero un archivo .ts.")
            return

        win = tk.Toplevel(self.root)
        win.title("Seleccionar programa (TS)")
        win.transient(self.root)
        win.resizable(False, False)

        cont = ttk.Frame(win, padding=10)
        cont.pack(fill="both", expand=True)

        ttk.Label(cont, text="Programas detectados:").grid(row=0, column=0, sticky="w")
        lista = tk.Listbox(cont, height=7, exportselection=False)
        lista.grid(row=1, column=0, sticky="nsew")
        cont.grid_rowconfigure(1, weight=1)
        cont.grid_columnconfigure(0, weight=1)

        # Mostrar solo "Canal N" (ocultar ID al usuario)
        for idx, d in enumerate(self.program_list, start=1):
            lista.insert("end", f"Canal {idx}")

        frm_manual = ttk.Frame(cont)
        frm_manual.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        ttk.Label(frm_manual, text="ID manual (program number):").pack(side="left")
        ent = ttk.Entry(frm_manual, width=10)
        ent.pack(side="left", padx=(6, 0))

        def refresh():
            if not win.winfo_exists():
                return
            lista.delete(0, 'end')
            for n in range(len(self.program_list)):
                lista.insert('end',f'Canal {n+1}')

        def rescan():
            lista.delete(0,'end')
            self._scan_ts_programs(refresh)

        ttk.Button(frm_manual, text="Re-escanear", command=rescan).pack(side="right")

        btns = ttk.Frame(cont)
        btns.grid(row=3, column=0, sticky="ew", pady=(10, 0))

        def aplicar():
            sel = lista.curselection()
            prog_id: Optional[int] = None
            if sel and not ent.get().strip():
                i = sel[0]
                if 0 <= i < len(self.program_list):
                    prog_id = int(self.program_list[i]['program'])
            else:
                val = ent.get().strip()
                if val:
                    if not val.isdecimal() or len(val)>5 or not 0<int(val)<=65535:
                        messagebox.showerror("Programa", "El ID debe ser numérico.")
                        return
                    prog_id = int(val)
            self._aplicar_programa(prog_id)
            win.destroy()

        # Invertido: Aplicar luego Cancelar
        btn_aplicar = ttk.Button(btns, text="Aplicar", command=aplicar)
        btn_aplicar.pack(side="right")
        btn_cancelar = ttk.Button(btns, text="Cancelar", command=win.destroy)
        btn_cancelar.pack(side="right", padx=(0, 8))

        # Botón para mostrar las Tablas PSI/SI
        def mostrar_tablas_psi_si():
            # Mostrar las tablas PSI/SI al presionar el botón
            if not self.current_media_path or not self.current_media_path.lower().endswith(".ts"):
                messagebox.showinfo("Error", "Abre primero un archivo .ts.")
                return

            psi_si_data = self.psi_text or "Sin datos. Vuelve a escanear el archivo."
            # Crear una nueva ventana para mostrar la salida
            win_tablas = tk.Toplevel(win)
            win_tablas.title("Tablas PSI/SI")

            text_area = tk.Text(win_tablas, wrap="none", height=20, width=80)
            bar = ttk.Scrollbar(win_tablas, orient='vertical', command=text_area.yview)
            bar.pack(side='right',fill='y')
            text_area.configure(yscrollcommand=bar.set)
            horizontal = ttk.Scrollbar(win_tablas,orient='horizontal',command=text_area.xview)
            horizontal.pack(side='bottom',fill='x')
            text_area.configure(xscrollcommand=horizontal.set)
            text_area.insert(tk.END, psi_si_data)
            text_area.configure(state="disabled")
            text_area.pack(fill="both",expand=True,padx=10,pady=10)
            win_tablas.transient(win)
            win_tablas.grab_set()
            def back():
                win_tablas.destroy()
                win.grab_set()
            win_tablas.protocol("WM_DELETE_WINDOW",back)

            btn_close = ttk.Button(win_tablas, text="Cerrar", command=back)
            btn_close.pack(pady=(0, 10))

        btn_tablas_psi_si = ttk.Button(btns, text="Tablas PSI/SI", command=mostrar_tablas_psi_si)
        btn_tablas_psi_si.pack(side="left")

        # Selección inicial según current_program_id
        if self.current_program_id is not None:
            for idx, d in enumerate(self.program_list):
                if d['program'] == self.current_program_id:
                    lista.selection_set(idx)
                    break

        win.grab_set()
        win.focus_force()


    def crear_ts_dialog(self, prefill_path1: Optional[str] = None):
        win = tk.Toplevel(self.root)
        win.title("Crear archivo .ts")
        win.transient(self.root)
        win.geometry(f"720x{min(720,win.winfo_screenheight()-90)}")

        nb = ttk.Notebook(win)
        nb.pack(fill="both", expand=True, padx=8, pady=8)

        # ---------- Pestaña 1: Fuentes ----------
        tab_src = ttk.Frame(nb)
        nb.add(tab_src, text="Fuentes")

        frm = ttk.Frame(tab_src, padding=8)
        frm.pack(fill="both", expand=True)

        ttk.Label(frm, text="Archivo 1 (mp4/avi):").grid(row=0, column=0, sticky="w")
        e_src1 = ttk.Entry(frm, width=60)
        e_src1.grid(row=0, column=1, sticky="ew", padx=6)
        btn_b1 = ttk.Button(frm, text="…", width=3)
        btn_b1.grid(row=0, column=2)

        var_second = tk.IntVar(value=0)
        chk_second = ttk.Checkbutton(frm, text="Usar segundo archivo", variable=var_second)
        chk_second.grid(row=1, column=0, sticky="w", pady=(8, 0))

        ttk.Label(frm, text="Archivo 2 (opcional):").grid(row=2, column=0, sticky="w")
        e_src2 = ttk.Entry(frm, width=60, state="disabled")
        e_src2.grid(row=2, column=1, sticky="ew", padx=6)
        btn_b2 = ttk.Button(frm, text="…", width=3)
        btn_b2.grid(row=2, column=2)

        ttk.Label(frm, text="Carpeta destino:").grid(row=3, column=0, sticky="w", pady=(8, 0))
        e_dst = ttk.Entry(frm, width=60, state="readonly")
        e_dst.grid(row=3, column=1, sticky="ew", padx=6)
        ttk.Button(frm, text="…", width=3, state="disabled").grid(row=3, column=2)

        frm.grid_columnconfigure(1, weight=1)

        def compute_dst() -> str:
            src1 = e_src1.get().strip()
            src2 = e_src2.get().strip() if var_second.get() else ""
            if not src1:
                return ""
            d = os.path.dirname(src1)
            stem1 = os.path.splitext(os.path.basename(src1))[0]
            if var_second.get() and src2:
                stem2 = os.path.splitext(os.path.basename(src2))[0]
                folder = f"{stem1}+{stem2}"
            else:
                folder = stem1
            return os.path.join(d, folder)

        def set_children_state(widget, state: str):
            for child in widget.winfo_children():
                try:
                    child.configure(state="readonly" if state=="normal" and isinstance(child,ttk.Combobox) else state)
                except Exception:
                    pass

        def browse(entry: ttk.Entry, exts=("*.mp4 *.avi",)):
            ft = [("Videos", exts[0]), ("Todos", "*.*")]
            p = filedialog.askopenfilename(title="Seleccionar archivo", filetypes=ft)
            if p:
                entry.delete(0, "end")
                entry.insert(0, p)
                update_dst()

        # ---------- Pestaña 2: A/V + PIDs ----------
        tab_av = ttk.Frame(nb)
        frm2 = ttk.Frame(tab_av, padding=8)

        lf1 = ttk.LabelFrame(frm2, text="Programa 1")
        ttk.Label(lf1, text="Resolución (-s):").grid(row=0, column=0, sticky="w")
        cb_res1 = ttk.Combobox(lf1, width=13, values=["720x480", "1280x720", "1920x1080"], state="readonly")
        cb_res1.set("1920x1080"); cb_res1.grid(row=0, column=1, sticky="w")

        ttk.Label(lf1, text="FPS (-r):").grid(row=0, column=2, sticky="w", padx=(12, 0))
        cb_fps1 = ttk.Combobox(lf1, width=13, values=["25", "29.97", "30"], state="readonly")
        cb_fps1.set("25"); cb_fps1.grid(row=0, column=3, sticky="w")

        ttk.Label(lf1, text="Aspect (-aspect):").grid(row=1, column=0, sticky="w")
        cb_aspect1 = ttk.Combobox(lf1, width=13, values=["4:3", "16:9"], state="readonly")
        cb_aspect1.set("16:9"); cb_aspect1.grid(row=1, column=1, sticky="w")

        ttk.Label(lf1, text="Bitrate video (kbps):").grid(row=1, column=2, sticky="w", padx=(12, 0))
        e_vbit1 = ttk.Entry(lf1, width=8); e_vbit1.insert(0, "8000"); e_vbit1.grid(row=1, column=3, sticky="w")

        ttk.Label(lf1, text="PID video (32-8190):").grid(row=2, column=0, sticky="w", pady=(8, 0))
        e_pidv1 = ttk.Entry(lf1, width=8); e_pidv1.insert(0, "2064"); e_pidv1.grid(row=2, column=1, sticky="w", pady=(8, 0))

        ttk.Label(lf1, text="PID audio (32-8190):").grid(row=2, column=2, sticky="w", padx=(12, 0), pady=(8, 0))
        e_pida1 = ttk.Entry(lf1, width=8); e_pida1.insert(0, "2083"); e_pida1.grid(row=2, column=3, sticky="w", pady=(8, 0))

        ttk.Label(lf1, text="Bitrate audio:").grid(row=3, column=0, sticky="w")
        cb_ab1 = ttk.Combobox(lf1, width=13, values=[
            "32000","48000","56000","64000","80000","96000","112000","128000",
            "160000","192000","224000","256000","320000","384000"
        ], state="readonly")
        cb_ab1.set("128000"); cb_ab1.grid(row=3, column=1, sticky="w")

        ttk.Label(lf1, text="Frecuencia (Hz):").grid(row=3, column=2, sticky="w", padx=(12, 0))
        cb_fs1 = ttk.Combobox(lf1, width=13, values=["32000","44100","48000"], state="readonly")
        cb_fs1.set("48000"); cb_fs1.grid(row=3, column=3, sticky="w")

        ttk.Label(lf1, text="Offset PTS audio:").grid(row=4, column=0, sticky="w", pady=(8, 0))
        e_pts1 = ttk.Entry(lf1, width=10); e_pts1.insert(0, "3600"); e_pts1.grid(row=4, column=1, sticky="w", pady=(8, 0))

        var_loop1 = tk.IntVar(value=0)

        lf2 = ttk.LabelFrame(frm2, text="Programa 2")
        ttk.Label(lf2, text="Resolución (-s):").grid(row=0, column=0, sticky="w")
        cb_res2 = ttk.Combobox(lf2, width=13, values=["720x480", "1280x720", "1920x1080"], state="readonly")
        cb_res2.set("1920x1080"); cb_res2.grid(row=0, column=1, sticky="w")

        ttk.Label(lf2, text="FPS (-r):").grid(row=0, column=2, sticky="w", padx=(12, 0))
        cb_fps2 = ttk.Combobox(lf2, width=13, values=["25", "29.97", "30"], state="readonly")
        cb_fps2.set("25"); cb_fps2.grid(row=0, column=3, sticky="w")

        ttk.Label(lf2, text="Aspect (-aspect):").grid(row=1, column=0, sticky="w")
        cb_aspect2 = ttk.Combobox(lf2, width=13, values=["4:3", "16:9"], state="readonly")
        cb_aspect2.set("16:9"); cb_aspect2.grid(row=1, column=1, sticky="w")

        ttk.Label(lf2, text="Bitrate video (kbps):").grid(row=1, column=2, sticky="w", padx=(12, 0))
        e_vbit2 = ttk.Entry(lf2, width=8); e_vbit2.insert(0, "8000"); e_vbit2.grid(row=1, column=3, sticky="w")

        ttk.Label(lf2, text="PID video (32-8190):").grid(row=2, column=0, sticky="w", pady=(8, 0))
        e_pidv2 = ttk.Entry(lf2, width=8); e_pidv2.insert(0, "2084"); e_pidv2.grid(row=2, column=1, sticky="w", pady=(8, 0))

        ttk.Label(lf2, text="PID audio (32-8190):").grid(row=2, column=2, sticky="w", padx=(12, 0), pady=(8, 0))
        e_pida2 = ttk.Entry(lf2, width=8); e_pida2.insert(0, "2103"); e_pida2.grid(row=2, column=3, sticky="w", pady=(8, 0))

        ttk.Label(lf2, text="Bitrate audio:").grid(row=3, column=0, sticky="w")
        cb_ab2 = ttk.Combobox(lf2, width=13, values=[
            "32000","48000","56000","64000","80000","96000","112000","128000",
            "160000","192000","224000","256000","320000","384000"
        ], state="readonly")
        cb_ab2.set("128000"); cb_ab2.grid(row=3, column=1, sticky="w")

        ttk.Label(lf2, text="Frecuencia (Hz):").grid(row=3, column=2, sticky="w", padx=(12, 0))
        cb_fs2 = ttk.Combobox(lf2, width=13, values=["32000","44100","48000"], state="readonly")
        cb_fs2.set("48000"); cb_fs2.grid(row=3, column=3, sticky="w")

        ttk.Label(lf2, text="Offset PTS audio:").grid(row=4, column=0, sticky="w", pady=(8, 0))
        e_pts2 = ttk.Entry(lf2, width=10); e_pts2.insert(0, "3600"); e_pts2.grid(row=4, column=1, sticky="w", pady=(8, 0))

        var_loop2 = tk.IntVar(value=0)

        lf1.grid(row=0, column=0, sticky="nsew", pady=(0, 8))
        lf2.grid(row=1, column=0, sticky="nsew")
        frm2.grid_columnconfigure(0, weight=1)
        rc_frame = ttk.Frame(frm2)
        rc_frame.grid(row=2,column=0,sticky='w',pady=12)
        ttk.Label(rc_frame,text='RC (decimal):').pack(side='left')
        e_rc = ttk.Entry(rc_frame,width=6)
        e_rc.insert(0,'20')
        e_rc.pack(side='left',padx=6)
        ttk.Label(rc_frame,text='Frecuencia de la NIT:').pack(side='left',padx=6)
        nit_ch = ttk.Combobox(rc_frame,state='readonly',width=23,
                              values=[f'Canal {i} ({motor.channel(i)})' for i in range(14,70)])
        nit_ch.current(next(i for i in range(56) if motor.channel(i+14)==self.last_tx['mf']))

        # ---------- Pestaña 3: Nombres/Tablas ----------
        tab_names = ttk.Frame(nb)
        frm3 = ttk.Frame(tab_names, padding=8)

        ttk.Label(frm3, text="Nombre de la Red:").grid(row=0, column=0, sticky="w")
        e_net = ttk.Entry(frm3, width=30); e_net.insert(0, "OdiseaStreamer"); e_net.grid(row=0, column=1, sticky="w")
        ttk.Label(frm3, text="Canal 1:").grid(row=1, column=0, sticky="w", pady=(6, 0))
        e_ch1 = ttk.Entry(frm3, width=30); e_ch1.insert(0, "Canal Odisea"); e_ch1.grid(row=1, column=1, sticky="w", pady=(6, 0))
        ttk.Label(frm3, text="Programa 1:").grid(row=2, column=0, sticky="w")
        e_pr1 = ttk.Entry(frm3, width=30); e_pr1.insert(0, "Programa Odisea"); e_pr1.grid(row=2, column=1, sticky="w")
        ttk.Label(frm3, text="Descripción 1:").grid(row=3, column=0, sticky="w")
        e_desc1 = ttk.Entry(frm3, width=40); e_desc1.insert(0, "Descripcion del programa"); e_desc1.grid(row=3, column=1, sticky="w")
        ttk.Label(frm3, text="Canal 2 (si hay segundo archivo):").grid(row=4, column=0, sticky="w", pady=(6, 0))
        e_ch2 = ttk.Entry(frm3, width=30); e_ch2.insert(0, "Canal 2"); e_ch2.grid(row=4, column=1, sticky="w", pady=(6, 0))
        ttk.Label(frm3, text="Programa 2:").grid(row=5, column=0, sticky="w")
        e_pr2 = ttk.Entry(frm3, width=30); e_pr2.insert(0, "Programa 2"); e_pr2.grid(row=5, column=1, sticky="w")
        ttk.Label(frm3, text="Descripción 2:").grid(row=6, column=0, sticky="w")
        e_desc2 = ttk.Entry(frm3, width=40); e_desc2.insert(0, "Descripcion 2"); e_desc2.grid(row=6, column=1, sticky="w")

        # --- Marquee pequeñito dentro de la ÚLTIMA pestaña (feedback de vida) ---
        # Será un Canvas con un rectángulo que se mueve de DERECHA a IZQUIERDA mientras se genera el TS.
        marquee_frame = ttk.Frame(frm3)
        marquee_frame.grid(row=7, column=0, columnspan=2, sticky="ew", pady=(16, 0))
        frm3.grid_columnconfigure(0, weight=0)
        frm3.grid_columnconfigure(1, weight=1)

        marquee_canvas = tk.Canvas(marquee_frame, height=6, highlightthickness=0, bg=self.root.cget("bg"))
        marquee_canvas.pack(fill="x", expand=True)
        # Rectángulo móvil
        marquee_rect = marquee_canvas.create_rectangle(0, 0, 60, 6, fill="#4a90e2", width=0)

        marquee_running = {"on": False}
        def marquee_reset():
            w = marquee_canvas.winfo_width()
            marquee_canvas.coords(marquee_rect, w, 0, w + 60, 6)

        def marquee_tick():
            if not marquee_running["on"]:
                return
            try:
                # mover 8 px por tick hacia la IZQUIERDA
                marquee_canvas.move(marquee_rect, -8, 0)
                x1, _, x2, _ = marquee_canvas.coords(marquee_rect)
                w = marquee_canvas.winfo_width()
                # si salió completamente por la izquierda, reaparece a la derecha
                if x2 <= 0:
                    marquee_canvas.coords(marquee_rect, w, 0, w + 60, 6)
            except Exception:
                pass
            # 30 ms por tick (ajustable)
            marquee_canvas.after(30, marquee_tick)

        def marquee_start():
            marquee_running["on"] = True
            marquee_reset()
            marquee_tick()

        def marquee_stop():
            marquee_running["on"] = False
            # dejar el rectángulo quieto (lo movemos al principio y no lanzamos más ticks)
            try:
                marquee_canvas.coords(marquee_rect, 0, 0, 60, 6)
            except Exception:
                pass

        nb.add(tab_av, text="A/V + PIDs"); frm2.pack(fill="both", expand=True)
        nb.add(tab_names, text="Nombres/Tablas"); frm3.pack(fill="both", expand=True)

        # --- Footer (global del diálogo) ---
        footer = ttk.Frame(win); footer.pack(fill="x", padx=8, pady=(0, 8))
        progbar = ttk.Progressbar(footer, mode="determinate", maximum=100, value=0)
        progbar.pack(side="left", fill="x", expand=True, padx=(0, 8))
        lbl_pct = ttk.Label(footer, text="0%"); lbl_pct.pack(side="left", padx=(0, 12))
        btn_close = ttk.Button(footer, text="Cerrar", width=10, command=win.destroy); btn_close.pack(side="left")
        btn_next = ttk.Button(footer, text="Siguiente"); btn_next.pack(side="right")
        btn_go = ttk.Button(footer, text="Generar TS", width=15)

        def toggle_block2(enable: bool):
            state = ("normal" if enable else "disabled")
            set_children_state(lf2, state)

        def toggle_names2(enable: bool):
            state = ("normal" if enable else "disabled")
            for w in (e_ch2, e_pr2, e_desc2):
                try:
                    w.configure(state=state)
                except Exception:
                    pass

        def update_dst(*_):
            e_src2.configure(state=("normal" if var_second.get() else "disabled"))
            dst = compute_dst()
            e_dst.configure(state="normal"); e_dst.delete(0, "end"); e_dst.insert(0, dst); e_dst.configure(state="readonly")
            second_on = (var_second.get() == 1)
            toggle_block2(second_on); toggle_names2(second_on)

        btn_b1.config(command=lambda: browse(e_src1))
        btn_b2.config(command=lambda: browse(e_src2))
        var_second.trace_add("write", update_dst)
        e_src1.bind("<FocusOut>", update_dst); e_src2.bind("<FocusOut>", update_dst)
        if prefill_path1: e_src1.insert(0, prefill_path1)
        win.after(0, update_dst)

        def on_tab_changed(_evt=None):
            idx = nb.index(nb.select())
            if idx in (0, 1):
                if not btn_next.winfo_ismapped(): btn_next.pack(side="right")
                if btn_go.winfo_ismapped(): btn_go.pack_forget()
            else:
                if btn_next.winfo_ismapped(): btn_next.pack_forget()
                if not btn_go.winfo_ismapped(): btn_go.pack(side="right")
        nb.bind("<<NotebookTabChanged>>", on_tab_changed); win.after(0, on_tab_changed)

        def validate_sources() -> bool:
            src1 = e_src1.get().strip()
            use2 = bool(var_second.get())
            src2 = e_src2.get().strip() if use2 else ""
            if not src1:
                messagebox.showerror("Crear TS", "Selecciona el Archivo 1."); return False
            if use2 and not src2:
                messagebox.showerror("Crear TS", "Selecciona el Archivo 2 o desmarca 'Usar segundo archivo'."); return False
            return True

        def _read_int(widget: ttk.Entry, name: str) -> Optional[int]:
            try: return int(widget.get().strip())
            except Exception:
                messagebox.showerror("Crear TS", f"{name} debe ser un número."); return None

        def _check_pid_range(pid: int, name: str) -> bool:
            if not (32 <= pid <= 8190) or pid in (1031,1032):
                messagebox.showerror("Crear TS", f"{name} debe estar en el rango 32..8190, excluyendo 1031 y 1032."); return False
            return True

        def validate_av_pids() -> bool:
            pidv1 = _read_int(e_pidv1, "PID video (Programa 1)")
            pida1 = _read_int(e_pida1, "PID audio (Programa 1)")
            if pidv1 is None or pida1 is None: return False
            if not _check_pid_range(pidv1, "PID video (Programa 1)"): return False
            if not _check_pid_range(pida1, "PID audio (Programa 1)"): return False
            pids = [pidv1, pida1]; labels = ["PID video P1", "PID audio P1"]
            if var_second.get():
                pidv2 = _read_int(e_pidv2, "PID video (Programa 2)")
                pida2 = _read_int(e_pida2, "PID audio (Programa 2)")
                if pidv2 is None or pida2 is None: return False
                if not _check_pid_range(pidv2, "PID video (Programa 2)"): return False
                if not _check_pid_range(pida2, "PID audio (Programa 2)"): return False
                pids += [pidv2, pida2]; labels += ["PID video P2", "PID audio P2"]
            if len(set(pids)) != len(pids):
                seen = {}; dups = []
                for val, label in zip(pids, labels):
                    if val in seen: dups.append(f"{label} = {val} dup con {seen[val]}")
                    else: seen[val] = label
                messagebox.showerror("Crear TS","PIDs repetidos:\n" + "\n".join(dups) + "\n\nTodos los PIDs deben ser distintos.")
                return False
            return True

        def next_tab():
            idx = nb.index(nb.select())
            if idx == 0:
                if not validate_sources(): return
                nb.select(1)
            elif idx == 1:
                if not validate_av_pids(): return
                nb.select(2)

        btn_next.config(command=next_tab)


        win.grab_set()
        btn_b2.config(state='disabled')
        var_second.trace_add('write',lambda *_:btn_b2.config(state='normal' if var_second.get() else 'disabled'))

        def close():
            if self.cancel:
                self.cancel.set()
                btn_close.config(state='disabled',text='Cancelando')
            else:
                win.destroy()

        def start_pipeline():
            if self.cancel or not validate_sources() or not validate_av_pids():
                return
            network = e_net.get().strip()
            try:
                sources = []
                rc = int(e_rc.get())
                if not 0 <= rc <= 255:
                    raise ValueError('RC fuera de rango')
                groups = [(e_src1,e_ch1,e_pr1,e_desc1,e_pidv1,e_pida1,cb_res1,cb_fps1,cb_aspect1,e_vbit1,cb_ab1,cb_fs1,e_pts1,var_loop1),
                          (e_src2,e_ch2,e_pr2,e_desc2,e_pidv2,e_pida2,cb_res2,cb_fps2,cb_aspect2,e_vbit2,cb_ab2,cb_fs2,e_pts2,var_loop2)]
                for group in groups[:1+var_second.get()]:
                    values = [str(w.get()).strip() for w in group]
                    for index in (4,5,9,10,11,12,13):
                        values[index] = int(values[index])
                    sources.append(motor.Source(*values))
            except ValueError:
                messagebox.showerror('Crear TS','Revisa los valores numéricos.',parent=win)
                return
            self.cancel = cancel = threading.Event()
            btn_go.config(state='disabled')
            nit_ch.config(state='disabled')
            e_rc.config(state='disabled')
            btn_close.config(text='Cancelar')
            for i in (0,1):
                nb.tab(i,state='disabled')
            toggle_names2(False)
            for w in (e_net,e_ch1,e_pr1,e_desc1):
                w.config(state='disabled')
            marquee_start()
            mhz = float(motor.channel(nit_ch.current()+14))

            def progress(p,msg):
                if p is not None:
                    progbar.config(value=p)
                    lbl_pct.config(text=f'{p}%')
                self._log('[TS] '+msg)

            def finish(result,err):
                self.cancel = None
                marquee_stop()
                if result:
                    self.last_tx['mf'] = f'{mhz:.3f}'
                    self.open_path(result)
                    win.destroy()
                elif cancel.is_set():
                    win.destroy()
                else:
                    btn_close.config(text='Cerrar',state='normal')
                    btn_go.config(state='normal')
                    nit_ch.config(state='readonly')
                    e_rc.config(state='normal')
                    for i in (0,1):
                        nb.tab(i,state='normal')
                    toggle_names2(bool(var_second.get()))
                    for w in (e_net,e_ch1,e_pr1,e_desc1):
                        w.config(state='normal')
                    self._log(err)
                    messagebox.showerror('Crear TS',err,parent=win)

            def worker():
                def notify(p,msg):
                    if sys.stdout:
                        print('[TS]',msg,flush=True)
                    self.log_queue.put((progress,p,msg))
                try:
                    result = motor.create(sources,network,cancel,notify,self.engine,mhz,rc)
                    self.log_queue.put((finish,result,None))
                except Exception as exc:
                    self.log_queue.put((finish,None,str(exc)))
            threading.Thread(target=worker,daemon=True).start()

        btn_go.config(command=start_pipeline)
        btn_close.config(command=close)
        win.protocol('WM_DELETE_WINDOW',close)


def main():
    root = tk.Tk()
    app = VLCApp(root)
    root.mainloop()

if __name__ == '__main__':
    main()

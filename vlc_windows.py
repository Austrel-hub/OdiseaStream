"""Reproductor de Windows. Un reproductor activo y, durante la última carga, un auxiliar en espera."""
import ctypes
import json
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path
from ctypes import wintypes

LIMIT = 4
COMMAND = [sys.executable, '-B', '-u', '-X', 'utf8', str(Path(__file__).resolve())]
QUERIES = ('get_time', 'get_length', 'get_position', 'video_get_track',
           'audio_get_track', 'audio_get_volume', 'is_playing')
ACTIONS = ('set_time', 'audio_set_volume', 'set_hwnd', 'play', 'stop')
STATS = ('decoded_video', 'decoded_audio', 'displayed_pictures', 'lost_pictures')


def serve():
    # El auxiliar no necesita Tk ni el motor para decodificar.
    deps = Path(__file__).resolve().parent / '.deps'
    dll = next(deps.glob('vlc-*/libvlc.dll'), None)
    if dll:
        sys.path.insert(0, str(deps))
        dll_dir = os.add_dll_directory(str(dll.parent))
        os.environ['PYTHON_VLC_LIB_PATH'] = str(dll)
        # VLC ya enumera la carpeta plugins junto a la DLL.
        os.environ.pop('VLC_PLUGIN_PATH', None)
        os.environ.pop('PYTHON_VLC_MODULE_PATH', None)
    import vlc
    # Adelantar la carga de DLL del TS local sin abrir medios ni crear ventanas.
    # Las distribuciones de VLC pueden omitir módulos o usar otros nombres.
    plugins = []
    if dll and os.environ.pop('ODISEA_VLC_STANDBY', None) == '1':
        for module in (
            'codec/libavcodec', 'demux/libts', 'codec/libmpg123',
            'video_output/libdirect3d11', 'text_renderer/libfreetype',
            'video_chroma/libswscale', 'video_chroma/libyuvp',
            'video_output/libdrawable', 'video_output/libwinhibit',
            'audio_filter/libsamplerate', 'audio_filter/libscaletempo',
            'packetizer/libpacketizer_mpegaudio', 'packetizer/libpacketizer_mpegvideo',
            'audio_mixer/libfloat_mixer', 'stream_filter/libcache_read',
            'stream_filter/librecord', 'misc/libxml',
        ):
            try:
                plugins.append(ctypes.WinDLL(str(dll.parent / 'plugins' / (module + '_plugin.dll'))))
            except OSError:
                pass  # libVLC elige los módulos disponibles durante la reproducción.
    lock = threading.Lock()
    def send(*data):
        with lock:
            print(json.dumps(data), flush=True)

    instance = player = None
    try:
        for line in sys.stdin:
            op, *args = json.loads(line)
            value = None
            try:
                if op == 'init':
                    if dll:
                        cache = dll.parent / 'plugins' / 'plugins.dat'
                        if cache.is_file() and cache.stat().st_size > 0:
                            args.append('--no-plugins-scan')
                        else:
                            args.append('--reset-plugins-cache')
                    instance = vlc.Instance(*args)
                    player = instance.media_player_new()
                    manager = player.event_manager()
                    names = ('MediaPlayerPlaying', 'MediaPlayerEndReached',
                             'MediaPlayerEncounteredError')
                    for name in names:
                        manager.event_attach(getattr(vlc.EventType, name),
                                             lambda ev, n=name: send('event', n, serial))
                    serial = 0
                elif op == 'load':
                    path, program, serial = args
                    media = instance.media_new(path)
                    try:
                        for opt in (':avcodec-hw=none', ':avcodec-threads=1', ':no-avcodec-dr'):
                            media.add_option(opt)
                        if program is not None:
                            media.add_option(f':program={int(program)}')
                        player.set_media(media)
                    finally:
                        media.release()
                elif op == 'stats':
                    media = player.get_media()
                    if media:
                        try:
                            stats = vlc.MediaStats()
                            media.get_stats(stats)
                            value = [getattr(stats, k) for k in STATS]
                        finally:
                            media.release()
                elif op == 'ended':
                    value = player.get_state() == vlc.State.Ended
                elif op in QUERIES + ACTIONS:
                    value = getattr(player, op)(*args)
                else:
                    raise ValueError(op)
                send('ok', value)
            except Exception as exc:
                send('error', str(exc))
    finally:
        if player is not None:
            player.stop()
            player.set_media(None)
            player.release()
        if instance is not None:
            instance.release()


class WindowsPlayer:
    def __init__(self, args, app):
        self.args = args
        self.events = app.log_queue
        self.callbacks = dict(MediaPlayerPlaying=app._playing,
                              MediaPlayerEndReached=app._ev_end_reached,
                              MediaPlayerEncounteredError=app._play_error)
        self.proc = None
        self.standby = None
        self._start()

    @staticmethod
    def _spawn(standby=False):
        env = dict(os.environ, ODISEA_VLC_STANDBY='1') if standby else None
        return subprocess.Popen(COMMAND, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                text=True, encoding='utf8', creationflags=subprocess.CREATE_NO_WINDOW)

    def _start(self, prepared=None):
        self.loads = 0
        self.serial = None
        self.replies = queue.Queue()
        self.proc = prepared if prepared is not None else self._spawn()
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()
        try:
            self._call('init', *self.args)
        except Exception:
            self.release()
            raise

    def _read(self):
        try:
            for line in self.proc.stdout:
                kind, *data = json.loads(line)
                if kind == 'event':
                    self.events.put((self.callbacks[data[0]], data[1]))
                else:
                    self.replies.put((kind, data[0]))
        finally:
            self.replies.put(('error', 'Se cerró el reproductor de VLC'))
            if self.serial is not None:
                self.events.put((self.callbacks['MediaPlayerEncounteredError'], self.serial))

    def _call(self, op, *args):
        self.proc.stdin.write(json.dumps([op, *args]) + '\n')
        self.proc.stdin.flush()
        # En el primer inicio VLC debe indexar los complementos locales.
        # El resto de órdenes conserva el plazo breve de reproducción.
        timeout = 120 if op == 'init' else 15
        deadline = time.monotonic() + timeout
        msg = wintypes.MSG()
        while True:
            try:
                kind, result = self.replies.get(timeout=.01)
                if kind == 'error':
                    raise RuntimeError(result)
                return result
            except queue.Empty:
                # Procesar mensajes síncronos de la ventana de vídeo sin extraer eventos Tk.
                ctypes.windll.user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)
                if time.monotonic() > deadline:
                    self.proc.kill()
                    raise TimeoutError(f'VLC no respondió a {op} en {timeout} s')

    def load(self, path, program, serial):
        if self.proc is None or self.loads >= LIMIT or self.proc.poll() is not None:
            prepared, self.standby = self.standby, None
            if prepared is not None and prepared.poll() is not None:
                self._close_process(prepared, None)
                prepared = None
            try:
                self.release()
            except Exception:
                if prepared is not None:
                    self._close_process(prepared, None)
                raise
            self._start(prepared)
        self.serial = serial
        self._call('load', str(path), program, serial)
        self.loads += 1
        if self.loads == LIMIT:
            # El nuevo proceso importa Python y libVLC y espera en stdin.
            # Solo init puede crear un reproductor o abrir el registro.
            try:
                self.standby = self._spawn(standby=True)
            except OSError:
                # Si faltan recursos, el próximo cambio arranca normalmente.
                self.standby = None

    def stop(self):
        self.serial = None
        if self.proc and self.proc.poll() is None:
            try:
                self._call('stop')
            except (OSError, RuntimeError):
                self.release()

    def release(self):
        self.serial = None
        try:
            if self.proc is not None:
                self._close_process(self.proc, self.reader)
                self.proc = None
        finally:
            if self.standby is not None:
                self._close_process(self.standby, None)
                self.standby = None

    def _close_process(self, proc, reader):
        try:
            proc.stdin.close()
        except OSError:
            pass
        # El cierre de la ventana de VLC puede enviar mensajes síncronos a Tk.
        deadline = time.monotonic() + (3 if reader is not None else 12)
        msg = wintypes.MSG()
        while proc.poll() is None:
            ctypes.windll.user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)
            if time.monotonic() >= deadline:
                proc.kill()
                proc.wait()
                break
            time.sleep(.01)
        if reader is not None:
            reader.join()
        proc.stdout.close()

    def stats(self, target):
        for k, value in zip(STATS, self._call('stats') or []):
            setattr(target, k, value)

    def __getattr__(self, name):
        if name in QUERIES + ACTIONS + ('ended',):
            return lambda *args: self._call(name, *args)
        raise AttributeError(name)


if __name__ == '__main__':
    serve()

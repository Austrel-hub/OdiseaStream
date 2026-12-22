# OdiseaStream

[![Pruebas](https://github.com/Austrel-hub/OdiseaStream/actions/workflows/pruebas.yml/badge.svg)](https://github.com/Austrel-hub/OdiseaStream/actions/workflows/pruebas.yml) · [Descargas](https://github.com/Austrel-hub/OdiseaStream/releases) · [Cambios](CHANGELOG.md)

Aplicación de escritorio para crear, inspeccionar y previsualizar flujos de transporte MPEG-TS de uno o dos servicios. Nace de un trabajo de tesis sobre televisión digital ISDB-T. Permite estudiar los paquetes, la señalización y el cambio de programa con medios sintéticos.

> **Beta para laboratorio.** Se probaron el procesamiento en archivos, la previsualización y el control de transmisión simulado. La salida física con DekTec DTA-115 y la recepción por RF quedan pendientes. La aplicación puede controlar hardware real si se instala DtPlay.

## Primera ejecución

Descarga el ZIP de la [versión beta](https://github.com/Austrel-hub/OdiseaStream/releases/tag/v0.1.0-beta.1) y extráelo en una carpeta con permiso de escritura. El paquete contiene fuentes Python. Utiliza Python 3.11 o 3.12 con Tk y [VLC 3 de escritorio](https://www.videolan.org/vlc/) de la misma arquitectura que Python. Para esta prueba se usa FFmpeg desde el sistema o mediante imageio-ffmpeg.

### Windows x64 · PowerShell

Desde la carpeta extraída, con Python y VLC ya instalados, ejecuta

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe crear_muestra.py
.\.venv\Scripts\python.exe OdiseaStream.py
```

### Ubuntu con sesión gráfica X11

```bash
sudo apt install python3-venv python3-tk vlc ffmpeg
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python crear_muestra.py
.venv/bin/python OdiseaStream.py
```

Crea la muestra una sola vez. El generador evita sobrescribir archivos. Con **Abrir**, selecciona `Muestra_dual.ts` y espera a ver **Programa (2)**. Pulsa **Previsualizar**. Cambia al segundo servicio desde **Programa → Canal 2 → Aplicar**. Verás barras de color. Los seis segundos de la muestra tienen audio silencioso. Para esta comprobación deja **Iniciar** sin pulsar.

## Guía del proyecto

| Objetivo | Documento |
| --- | --- |
| Generar un múltiplex y ajustar los PID | [Manual de uso](docs/uso.md) |
| Entender la cadena OpenCaster y los relojes | [Arquitectura](docs/arquitectura.md) |
| Consultar los hallazgos y reproducir las pruebas | [Validación](docs/validacion.md) |
| Notificar problemas sin divulgar datos | [Seguridad](SECURITY.md) |
| Proponer cambios | [Contribución](CONTRIBUTING.md) |

## Distribución

El repositorio todavía no declara una licencia de uso para el código propio. Las dependencias externas conservan sus respectivas licencias. El paquete de fuentes no incluye VLC, FFmpeg, OpenCaster, TSDuck, DtPlay ni controladores de hardware.

# OdiseaStream

[![Pruebas](https://github.com/Austrel-hub/OdiseaStream/actions/workflows/pruebas.yml/badge.svg)](https://github.com/Austrel-hub/OdiseaStream/actions/workflows/pruebas.yml) · [Descargas](https://github.com/Austrel-hub/OdiseaStream/releases) · [Cambios](CHANGELOG.md)

Aplicación de escritorio para crear, inspeccionar y previsualizar flujos de transporte MPEG-TS de uno o dos servicios. Nace de un trabajo de tesis sobre televisión digital ISDB-T. Permite estudiar los paquetes, la señalización y el cambio de programa con medios sintéticos.

> **Beta para laboratorio.** Se probaron el procesamiento en archivos, la previsualización y el control de transmisión simulado. La salida física con DekTec DTA-115 y la recepción por RF quedan pendientes. La aplicación puede controlar hardware real si se instala DtPlay.

## Instalador autónomo para Windows x64

[**Descargar OdiseaStream para Windows x64**](https://github.com/Austrel-hub/OdiseaStream/releases/download/v0.1.0-beta.3/OdiseaStream-0.1.0-beta.3-Windows-x64-Setup.exe) · [Sumas SHA-256](https://github.com/Austrel-hub/OdiseaStream/releases/download/v0.1.0-beta.3/SHA256-Windows.txt) · [Validación del instalador](https://github.com/Austrel-hub/OdiseaStream/actions/workflows/windows.yml)

**Actualización desde beta.2.** Cierra OdiseaStream y ejecuta el instalador de la beta.3 en la misma carpeta. Incluye las correcciones de la fase 5.10. Si personalizaste el código, guarda una copia antes de actualizar. Consulta el [historial](CHANGELOG.md) y las [mediciones de la instalación corregida](docs/validacion.md).

1. Descarga únicamente el archivo **Setup.exe** indicado arriba. Instala por usuario en Windows 10 u 11 de 64 bits. El paquete funciona sin descargar dependencias durante la instalación.
2. Abre **OdiseaStream** desde Inicio. Selecciona **Abrir** y elige **Muestra_dual.ts** en la carpeta del programa. La ubicación predeterminada es `%LOCALAPPDATA%\Programs\OdiseaStream`.
3. Selecciona **Previsualizar** y cambia a **Canal 2** en **Programa** para comprobar las barras de color. La muestra es silenciosa. Para desinstalar, usa **Configuración → Aplicaciones**.

El paquete incluye el entorno privado de Python 3.13.17 con Tcl/Tk, python-vlc 3.0.21203, libVLC 3.0.24 y FFmpeg 8.1.3. La inspección básica usa el lector integrado. TSDuck y la ruta alternativa OpenCaster son opcionales. Los controladores y DtPlay se obtienen por separado para la DTA-115.

**Integridad.** El instalador carece de firma Authenticode. Windows puede mostrar un aviso de editor desconocido. Descarga también SHA256-Windows.txt en la misma carpeta y comprueba el SHA-256 con PowerShell antes de abrir el archivo. Si difiere, descarta la descarga.

```powershell
$archivo = 'OdiseaStream-0.1.0-beta.3-Windows-x64-Setup.exe'
$huella = (Get-FileHash -LiteralPath $archivo -Algorithm SHA256).Hash
(Get-Content .\SHA256-Windows.txt) -contains "$huella  $archivo"
```

La comparación debe devolver **True**. La huella comprueba la integridad del archivo y no acredita la identidad del editor.

El instalador incorpora [FFmpeg](https://ffmpeg.org/) bajo LGPL 2.1 o posterior y bibliotecas de [VideoLAN](https://www.videolan.org/). Se adjuntan las [fuentes de FFmpeg](https://github.com/Austrel-hub/OdiseaStream/releases/download/v0.1.0-beta.3/FFmpeg-n8.1.3.tar.gz), las [fuentes de VLC](https://github.com/Austrel-hub/OdiseaStream/releases/download/v0.1.0-beta.3/vlc-3.0.24.tar.xz) y la [receta de compilación](https://github.com/Austrel-hub/OdiseaStream/tree/v0.1.0-beta.3/windows). Las licencias están en la carpeta **licencias** del programa.

[Construcción y pruebas en Windows](windows/README.md)

## Primera ejecución desde las fuentes

Descarga el ZIP de la [versión beta](https://github.com/Austrel-hub/OdiseaStream/releases/tag/v0.1.0-beta.3) y extráelo en una carpeta con permiso de escritura. El paquete contiene fuentes Python. Utiliza Python 3.11 o 3.12 con Tk y [VLC 3 de escritorio](https://www.videolan.org/vlc/) de la misma arquitectura que Python. Para esta prueba se usa FFmpeg desde el sistema o mediante imageio-ffmpeg.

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

# Arquitectura y decisiones de diseño

La referencia funcional procede de la interfaz de octubre de 2025. Se reconstruyeron la creación de TS, la selección de servicio, el visor y el control de transmisión a partir de material parcial. El código actual incorpora las correcciones posteriores. La correspondencia se evalúa por comportamiento.

```mermaid
flowchart LR
  A[Una o dos fuentes] --> B[FFmpeg]
  B --> C[OpenCaster]
  B --> D[Múltiplex FFmpeg]
  C --> E[Señalización y relojes]
  D --> E
  E --> F[Verificación TS]
  G[TS existente] --> F
  F --> H[Inspector PSI/SI]
  F --> I[Previsualización VLC]
  F --> J[Control opcional de DtPlay]
```

## Módulos

| Archivo | Alcance |
| --- | --- |
| [OdiseaStream.py](../OdiseaStream.py) | Ventanas Tk, trabajos de conversión, selección de programa, registro y ciclo de transmisión. |
| [motor.py](../motor.py) | Validación de parámetros, procesos de codificación, multiplexación, cálculo temporal y control de salidas. |
| [verificacion.py](../verificacion.py) | Sincronismo, secciones, PID, comprobación del archivo y estimación de tasa. |
| [OS_Resource/tablas.py](../OS_Resource/tablas.py) | Generación de tablas, CRC, descriptores y empaquetado. |
| [vlc_windows.py](../vlc_windows.py) | Auxiliar de vídeo de Windows con tuberías privadas y límite de cuatro cargas. |

## Transporte

La ruta FFmpeg combina vídeo MPEG-2 y audio MP2 y sustituye la señalización y el relleno conservando la longitud. OpenCaster trabaja con flujos elementales y PES. Requiere `esvideompeg2pes` o `esvideo2pes`, `esaudio2pes`, `pesvideo2ts`, `pesaudio2ts`, `tscbrmuxer` y `tsstamp`. Se emplea la sintaxis b/c/o del multiplexor. Los auxiliares se invocan mediante listas de argumentos.

En OpenCaster se desactiva la audiodescripción con −1 antes del PTS en unidades de 90 kHz. Para MP2 se considera la longitud de trama, 14 bytes de cabecera PES y la capacidad útil de los paquetes TS de 188 bytes. Un audio de 192 kbit/s a 48 kHz requirió 250 666 bit/s de transporte en la prueba. Se añaden paquetes nulos a las entradas para evitar que se corte el servicio más largo. Tras el sellado se recalculan las referencias PCR por PID usando la posición de los paquetes.

La PAT identifica los programas y la PMT enumera sus componentes. La SDT, NIT y BAT describen servicios, red y agrupaciones. Ambas EIT comparten el PID 18. El evento final se alinea con la TDT y la TOT y su duración se estima con el último paquete de audio por servicio. Las tablas temporales del archivo se repiten al volver al inicio. La TOT no contiene un desplazamiento horario regional. Los nombres con caracteres extendidos emplean ISO-8859-15 y el selector 0x0B.

Los auxiliares [simple](../OS_Resource/generar_tablas_py2.py) y [dual](../OS_Resource/generar_tablas_dual.py) se ejecutan con Python 3. El nombre histórico del primero conserva el sufijo py2. Usa directorios de salida vacíos porque los nombres de las tablas son fijos. El archivo null.ts contiene un único paquete de relleno estándar de 188 bytes.

## Inspección y reproducción

Se verifica el sincronismo del archivo y se buscan PAT, PMT y datos audiovisuales durante los primeros 65 536 paquetes. Los servicios de solo audio o de señalización tardía pueden quedar bloqueados. El visor usa tstables de TSDuck si está disponible. Ante fallo o espera agotada recurre al lector integrado. La tasa de transporte se propone desde PCR y, cuando falta esa estimación, se sugiere 29 958 294 bit/s.

En Windows el proceso auxiliar de VLC se renueva antes de la quinta carga. Una vuelta, un cambio de servicio o un reinicio pueden consumir una carga. La generación de reproducción permite descartar eventos atrasados. Tk conserva el control del proceso de transmisión. Linux utiliza libVLC directamente. Al cambiar de canal se intenta adelantar un segundo la posición y en bucle se reinicia el monitor a los dos segundos si el clip lo admite. Son ajustes aproximados de la previsualización.

## Cambios de la beta.2

El auxiliar evita importar Tk y el motor cuando arranca. La inicialización admite 120 segundos para crear la caché de complementos y las demás órdenes, 15 segundos. Si la caché privada existe y tiene contenido, el auxiliar pide a VLC que evite una nueva exploración.

En Windows, la recuperación de posición espera la confirmación de reproducción y un reloj positivo, con un límite de 30 segundos y verificación de la generación vigente. Al reiniciar en bucle, la selección de programa se pospone durante el salto y 1,5 segundos posteriores. Solo queda pendiente la petición más reciente. Detener cancela los temporizadores de salto y selección. El supervisor comprueba las pistas y la presentación de imágenes antes de dar el cambio por completado.

## Renovación de VLC en la beta.3

Al completar cuatro cargas, WindowsPlayer crea un proceso en espera que importa libVLC y anticipa la carga de las DLL disponibles para transporte, audio y vídeo. Espera órdenes sin abrir el medio. La instancia y el reproductor se crean al recibir init, después de cerrar el anterior. Si no se pudo crear el auxiliar o ya terminó, el siguiente cambio usa el arranque ordinario.

Al cerrar se liberan ambos procesos. En la prueba larga el auxiliar en espera llegó a 33,27 MiB de memoria privada y 162 identificadores. En el informe de Windows, la columna espera permite distinguir esta reserva temporal de un crecimiento acumulado.

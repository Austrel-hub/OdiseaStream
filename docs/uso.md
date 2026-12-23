# Manual de uso

[Instalación y muestra](../README.md) · [Validación](validacion.md)

## Actualizar en Windows

Cierra la aplicación y ejecuta el instalador de la beta.3 en la carpeta de la beta.2. La beta.3 incluye la precarga de VLC y sustituye al parche local de la fase 5.10. El instalador conserva el identificador de la aplicación y mantiene la instalación por usuario. Verifica la versión en Configuración → Aplicaciones. Guarda los proyectos y cualquier código personalizado fuera de la carpeta de instalación.

La primera apertura de VLC puede tardar mientras se crea la caché local. Durante un reinicio en bucle la selección puede demorarse hasta que el reproductor esté listo. La última petición de cambio sustituye a las anteriores. Detener cancela las solicitudes pendientes. La recuperación de posición es aproximada.

## Crear un TS

1. Selecciona **Crear TS**. Utiliza fuentes con una pista de vídeo y una de audio. Activa la segunda entrada para crear dos servicios.
2. En **A/V + PIDs**, elige resolución, frecuencia de cuadros, tasas y frecuencia de muestreo. Cada flujo requiere un PID distinto. Los valores iniciales de vídeo y audio son 2064 y 2083 para el primer programa, 2084 y 2103 para el segundo.
3. En **Nombres/Tablas**, indica red, canales, eventos y descripciones. El RC común se expresa en decimal y se escribe en la NIT. Su valor inicial es 20.
4. Pulsa **Generar TS**. La salida queda junto a la primera fuente en una carpeta derivada de sus nombres. Se conservan los intermedios y el registro local. Abre el archivo final que carga el programa.
5. Espera la inspección. En **Programa → Tablas PSI/SI** revisa PAT, PMT y nombres. Los identificadores de los programas de ejemplo son 59232 y 59233.

A 29 958 294 bit/s, cada copia de una hora requiere unos 13,48 GB decimales. Reserva espacio adicional para intermedios. Si las fuentes duran tiempos distintos, el servicio corto se agota antes. La intercalación puede requerir más memoria. Cancelar conserva resultados parciales.

## Motores

La variable `ODISEA_MOTOR` acepta `auto`, `ffmpeg` y `opencaster`. El modo automático prefiere la cadena OpenCaster cuando detecta todas sus herramientas. Para seleccionar FFmpeg en PowerShell, ejecuta `$env:ODISEA_MOTOR='ffmpeg'` antes de iniciar la aplicación. Para escoger OpenCaster en Linux, ejecuta `ODISEA_MOTOR=opencaster .venv/bin/python OdiseaStream.py`. Solo OpenCaster aplica el PTS manual.

## Control de transmisión

**Previsualizar** reproduce localmente el servicio seleccionado. **Iniciar** abre la configuración de transmisión. Al confirmar, la aplicación prepara el lanzamiento de DtPlay con un retardo de dos segundos. **Detener** cancela el arranque pendiente o detiene el proceso. El selector solo cambia la previsualización. DtPlay recibe el múltiplex completo. La repetición del monitor y el parámetro de repetición del transmisor cumplen funciones distintas.

La ruta física requiere controladores, DTA-115 y un DtPlay compatible en la carpeta de la aplicación o en PATH. Comprueba los ajustes en un banco autorizado y aislado antes de cualquier ensayo físico. Los valores iniciales son ejemplos. El monitor local no comprueba la recepción de la señal.

## Diagnóstico

| Síntoma | Comprobación |
| --- | --- |
| Fallo al cargar VLC | Comprueba libVLC, sus complementos, python-vlc y la arquitectura de Python. En Windows conserva vlc_windows.py junto a la aplicación. |
| Inicio deshabilitado | Espera el escaneo y vuelve a abrir el TS si se modificó. Se requieren audio, vídeo y señalización detectable al inicio. |
| Faltan herramientas de OpenCaster | Revisa los seis ejecutables en PATH o selecciona FFmpeg. |
| Registro muy grande | Cierra la aplicación y revisa los registros localmente antes de compartir cualquier extracto. |

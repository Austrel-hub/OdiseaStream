# Validación experimental

Los resultados corresponden a campañas sucesivas con medios sintéticos. Cada campaña tuvo un alcance distinto. Las cifras no deben sumarse como si fueran pruebas independientes de una misma versión. El procedimiento verifica archivos y control local. Quedan pendientes la salida RF, la recepción en hardware, la calidad perceptual y la operación durante varios días.

## Reconstrucción y controles iniciales

El primer examen dio 118 comprobaciones correctas, seis observaciones y dos fallos. La fase 5.2 repitió los 126 casos con criterios revisados y añadió 22, con 148 resultados correctos. Incluyó el rechazo de un TS inválido, de una sustitución del archivo ya examinado y de una salida nula aun cuando el proceso devolviera éxito. Se detectaron CRC incorrectos, ausencia de PMT, PID erróneos y pérdida de sincronismo en el paquete 70 001. Se verificaron BAT, TDT, TOT y nombres en español, la respuesta ante bloqueo de tstables y la propuesta de tasa mediante PCR.

## OpenCaster en Ubuntu

En Ubuntu Base 22.04.5 x86-64 bajo QEMU se utilizaron OpenCaster 3.2.2+dfsg-1.1, Python 3.10.4 y FFmpeg 7.0.2. Los seis binarios reales superaron 39 controles finales de la cadena. No se conoce la compilación exacta del laboratorio original.

- Se detectó la variante esvideompeg2pes y se corrigió la posición del PTS. Se comprobaron valores 3600 y 4321 en PES y TS.
- El multiplexor se detenía al agotarse la primera entrada y entregaba 83 de 100 tramas de audio. El relleno permitió recuperar el contenido completo.
- La lectura final de esvideompeg2pes omitía tres bytes. Se agregaron temporalmente bytes de protección y se comprobó el contenido elemental completo.
- Se corrigieron los PCR tras tsstamp. Una ejecución posterior produjo una salida truncada pese al código cero. Ahora se comprueba la longitud y solo se retira un paquete extra si es idéntico al último esperado.

## HD y Full HD

La fase 5.4 superó 236 controles en ocho escenarios. La salida más larga entregó 90 000 cuadros y 150 000 tramas de audio por servicio. La mayor diferencia de tiempos de audio y vídeo medida al inicio o al final fue de 22,44 ms, redondeada hacia arriba. Los patrones se escalaron desde 320 × 180. Esta medición no evalúa detalle de cámara en HD nativo.

| Ensayo | Duración | Resolución y fps | Video en Mbit/s | MP2 en kbit/s | Audio en kHz |
|---|---|---|---|---|---|
| Hora continua | 60 min | 720p25 + 1080p25 | 4,5 + 8,5 | 128 + 192 | 48 + 48 |
| Mixto | 10 min | 720p25 + 1080p25 | 4,5 + 8,5 | 128 + 192 | 48 + 48 |
| HD | 3 min | 720p30 | 3,5 | 96 | 32 |
| Full HD | 3 min | 1080p29,97 | 10,5 | 256 | 44,1 |
| Duraciones distintas | 90 y 120 s | 1080p25 + 720p30 | 8 + 5 | 224 + 160 | 48 + 44,1 |
| Dos HD | 2 min | 720p25 + 720p29,97 | 3 + 5,5 | 128 + 192 | 44,1 + 32 |
| Dos Full HD | 2 min | 1080p25 + 1080p30 | 11 + 12 | 320 + 384 | 48 + 48 |
| Ubuntu | 2 min | 720p25 + 1080p25 | 4 + 8 | 128 + 192 | 48 + 48 |

En el ensayo desigual se preservaron los finales de ambos servicios, se ajustó la intercalación y se obtuvieron eventos de 90 y 120 segundos. La posición de cada marca TDT/TOT se calcula desde el origen para evitar errores acumulados de redondeo. Se observaron 600 marcas consecutivas en diez minutos.

## Windows y VLC 3.0.21

En la fase 5.5, una sesión de tres horas con 127 cambios y 59 repeticiones mostró crecimiento de identificadores de Windows, principalmente objetos Event. El servicio fijo permaneció estable. Cambiar la salida a WinGDI o recrear el reproductor en el mismo proceso no resolvió el crecimiento. La fase 5.6 acotó la vida del auxiliar de vídeo. La causa interna exacta de la retención sigue sin determinarse.

Con 14 cambios en 120 segundos activos, la diferencia de medianas pasó de +237 a +1,5 identificadores. En el ensayo posterior de 90 minutos activos se midieron la interfaz y el auxiliar juntos. El primer recuento fue 601, el último 603 y el máximo muestreado 642.

| Etapa de 30 minutos | Cambios | Muestras | Variación de identificadores | Pico privado |
| --- | ---: | ---: | ---: | ---: |
| Mixto, programa fijo | 0 | 181 | +5 | 179,39 MiB |
| Dos Full HD | 39 | 188 | −1 | 239,16 MiB |
| Dos HD con recuperación | 24 | 183 | 0 | 186,64 MiB |

Las [552 muestras](estabilidad.csv) usan tiempo activo acumulado en segundos. `handles` suma `gui` y `vlc`. La columna `privados_MB` está en MiB. Los contadores de decodificación y presentación se reinician en cada carga. Se resta la mediana de las muestras 7 a 30 de la mediana de las últimas 24 por etapa. El muestreo puede omitir máximos breves.

Se comprobaron 26 repeticiones, seis recuperaciones de fallos inducidos contando la preparación y 27 cierres de VLC con código cero. La pausa máxima entre actualizaciones de Tk fue de 3,019 segundos. El ensayo empleó audio con salida ficticia y un proceso de Python en lugar de DtPlay. Pasaron también 36 controles de interfaz, ocho de ciclos y el arranque sin VLC. En cambios rápidos la previsualización puede mostrar pocas imágenes entre recargas.

## Fase 5.8 · Correcciones incorporadas a la beta.2

La beta.1 instalada desde GitHub tuvo un fallo de inicio. Crear la caché de VLC tardó 51,318 s y el plazo era 15 s. Tras crearla, un cambio Full HD superó el umbral de 15 s sin imágenes a los 31 minutos y 30 segundos activos. Después de corregir la carga y la recuperación de posición, otra sesión se detuvo cuando coincidieron una vuelta y un cambio de canal. La aplicación ahora coordina ambas operaciones.

El ensayo completo se hizo con la instalación de beta.1 corregida localmente, usando Python 3.13.17 y VLC 3.0.24. La beta.2 incorpora los [tres archivos exactos verificados](../windows/beta2.sha256). Los intentos interrumpidos se excluyeron del cómputo. La validación del instalador nuevo se ejecuta aparte.

| Etapa de 30 minutos | Cambios | Muestras | Variación de identificadores | Pico privado |
| --- | ---: | ---: | ---: | ---: |
| Mixto, programa fijo | 0 | 181 | +17 | 182,67 MiB |
| Dos Full HD | 39 | 191 | +1 | 250,73 MiB |
| Dos HD con recuperación | 24 | 192 | 0 | 219,59 MiB |

Las [564 muestras](estabilidad-beta2.csv) usan el mismo criterio de medianas explicado arriba. El tiempo activo fue de 5 400,13 s. Se confirmaron imágenes en los 63 cambios, con mediana de 2,037 s y máximo de 10,955 s. Se observaron 29 vueltas, siete recuperaciones de fallos simulados y 28 cierres limpios de VLC. Los identificadores conjuntos pasaron de 588 a 593, con pico de 621. La pausa máxima entre actualizaciones de Tk alcanzó 4 s. Puede haber interrupciones visibles de previsualización.

## Cómo repetir las pruebas locales

Desde la raíz, con el entorno virtual activado y Python sin optimización, ejecuta

```bash
python probar_componentes.py
python probar_ts.py
python crear_muestra.py
python probar_interfaz.py
```

Si la muestra ya existe, omite su creación. Las dos primeras pruebas cubren componentes y decodificación con FFmpeg. La última requiere escritorio, Tk y VLC. Comprueba también la selección del segundo servicio si existe la muestra.

En Windows x64, para ejecutar el [supervisor](../pruebas/ensayo.py) con la muestra de seis segundos, utiliza `python pruebas/ensayo.py piloto sesion_corta`. Escoge un nombre de carpeta nuevo. El supervisor impide lanzar DtPlay y guarda un panel local en la carpeta de sesión. Crea allí un archivo vacío llamado DETENER para interrumpir la prueba.

Para el modo `python pruebas/ensayo.py 90min sesion_larga`, prepara primero tres TS de dos servicios con los perfiles Mixto, Dos Full HD y Dos HD de la tabla. Usa los PID y programas predeterminados. Guarda los archivos como `pruebas/medios/mixto/mixto.ts`, `pruebas/medios/doble1080/doble1080.ts` y `pruebas/medios/doble720/doble720.ts`. El supervisor cambia cada 45 y 75 segundos en las dos últimas etapas. Reserva tiempo adicional para preparación y reinicios. Los medios y registros de cada equipo se generan localmente.

### Ensayo rápido de actualización en Windows

Con el entorno activado y Muestra_dual.ts disponible, usa una carpeta de sesión nueva. El generador crea dos minutos de doble Full HD con audio silencioso. Reserva espacio para el TS de unos 450 MB y los archivos de trabajo. El script evita sobrescribir un TS existente. Si ya cuentas con el perfil doble1080, omite la primera orden.

```powershell
python pruebas/preparar_fullhd.py
$env:ENSAYO_CAMBIOS = '120'
$env:INTERVALO_CAMBIO = '8'
try {
    python pruebas/ensayo.py piloto cambios_locales
} finally {
    Remove-Item Env:ENSAYO_CAMBIOS, Env:INTERVALO_CAMBIO
}
```

El resultado registra el tiempo hasta confirmar imagen, programa y pistas. El [flujo de Windows](../windows/README.md) realiza esta verificación tras actualizar la instalación anterior. Se mantiene la simulación de DtPlay.

## Fase 5.10 · Precarga incorporada a la beta.3

La beta.2 descargada desde GitHub se detuvo a los 86 min 37 s activos. El cambio 62 superó el límite de 15 s para confirmar imagen tras renovar el auxiliar. El transmisor simulado seguía activo. Precargar solo el proceso dejó una pausa de más de 12 s sin avance del reloj al reiniciar el TS. Se añadió la precarga de módulos de VLC y se conservaron ambos límites.

La instalación de beta.2 corregida localmente completó 5 400,09 s activos. El reproductor, la aplicación y el supervisor coinciden con las [huellas de beta.3](../windows/beta3.sha256). El generador de informes se actualizó para mostrar la nueva versión. La prueba de 90 minutos precede a la construcción del instalador beta.3.

| Etapa de 30 min | Muestras | Pico privado (MiB) | Variación de identificadores |
| --- | ---: | ---: | ---: |
| Servicio fijo mixto | 181 | 213,01 | −142 |
| Dos Full HD, cambios cada 45 s | 200 | 348,93 | +0,5 |
| Dos HD, cambios cada 75 s y recuperación | 191 | 258,07 | −0,5 |

Las [572 muestras](estabilidad-beta3.csv) suman gui, vlc y espera en handles. privados_MB incluye privados_espera. La presencia temporal del auxiliar explica buena parte del descenso inicial. Se comparan las medianas de las muestras 7 a 30 y las últimas 24 de cada etapa.

Se confirmaron 63 cambios con mediana de 4,298 s y máximo de 9,815 s. Hubo 28 bucles, siete fallos inducidos recuperados y 28 cierres de auxiliares con código cero. La pausa máxima del bucle de interfaz fue de 1,166 s. Se decodificó audio con salida silenciosa y transmisión simulada. La emisión RF y la DTA-115 siguen pendientes.

La [validación del instalador](../windows/README.md) cubre la instalación limpia, la actualización desde beta.2 y un ensayo corto de doble Full HD.

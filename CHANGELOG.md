# Historial de cambios

## v0.1.0-beta.3

- Windows prepara un auxiliar de VLC al llegar a la cuarta carga. El siguiente cambio de servicio o retorno al inicio puede reutilizar el proceso preparado.
- El supervisor incluye los recursos del auxiliar en espera y registra la primera carga tras la renovación. El [informe de estabilidad](docs/validacion.md) incluye 572 muestras de la fase 5.10.
- El instalador incorpora el parche local. La validación automática comprueba la actualización desde beta.2, la conservación de datos y la precarga en doble Full HD.

## v0.1.0-beta.2

- El primer arranque del auxiliar VLC dispone de hasta 120 segundos para indexar los complementos. Las operaciones ordinarias conservan el plazo de 15 segundos. Con una caché local ya creada se evita el escaneo recurrente.
- El cambio de servicio espera a que VLC avance antes de recuperar la posición. Durante el reinicio en bucle se agrupan las solicitudes y se cancela la pendiente al detener.
- El supervisor muestra el fallo de inicio antes de consultar el proceso y confirma imagen, programa y PID tras cada cambio.
- La construcción usa el código del mismo commit y coteja tres SHA-256. La validación de Windows incluye instalación limpia, actualización desde beta.1, doble Full HD y desinstalación.

Se puede actualizar sobre beta.1 con la aplicación cerrada. No se requiere el parche separado. La salida RF queda pendiente.

## v0.1.0-beta.1

Primera publicación del proyecto reconstruido. Las fases 5.2 a 5.6 identifican campañas internas de validación.

- Instalador autónomo para Windows x64 con muestra dual y comprobación de instalación y desinstalación.
- Interfaz Tk con visor PSI/SI, selección de servicio, previsualización VLC y creación de TS simples o dobles.
- Rutas de generación FFmpeg y OpenCaster con verificación del flujo final.
- Correcciones de audio PES, relleno, PCR, horarios EIT y fuentes de distinta duración.
- Reproducción aislada en Windows para limitar la acumulación de identificadores.
- Pruebas con patrones sintéticos y control de transmisión simulado.

La salida RF con DTA-115 sigue sin validarse. Consulta los [resultados y limitaciones](docs/validacion.md).

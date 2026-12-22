# Contribuir a OdiseaStream

Describe el problema y el resultado esperado con fuentes sintéticas. Indica sistema, versión de Python, versión de VLC, motor y configuración de servicios. Para vulnerabilidades utiliza el [canal privado](SECURITY.md).

1. Crea una rama desde main y limita el cambio a un objetivo verificable.
2. Incluye una prueba que reproduzca el problema y actualiza el manual si cambia el comportamiento.
3. Sigue el [protocolo de pruebas](docs/validacion.md). Declara qué pruebas ejecutaste y si empleaste simulación. Mantén el hardware desconectado para las pruebas de software.
4. Revisa `git diff --cached` y los nombres de archivos. Omite grabaciones, resultados de usuario, dependencias instaladas, rutas personales y secretos.
5. Incluye en la solicitud de cambios el motivo, los resultados y cualquier limitación conocida.

El proyecto aún no declara una licencia. Aclara los permisos de distribución antes de incorporar código de terceros.

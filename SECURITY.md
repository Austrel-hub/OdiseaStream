# Seguridad

Para comunicar una vulnerabilidad utiliza [Report a vulnerability](https://github.com/Austrel-hub/OdiseaStream/security/advisories/new). Indica la versión, el sistema operativo, el efecto observado y los pasos mínimos con medios sintéticos. Evita publicar detalles sensibles en issues o solicitudes de cambios.

- Usa fuentes y herramientas de confianza. Revisa la procedencia de los ejecutables disponibles en PATH y en la carpeta del programa.
- Ejecuta las pruebas con una cuenta sin privilegios elevados y sin transmisor físico conectado.
- Los registros de VLC, las órdenes, los volcados PSI/SI y los archivos de transporte pueden incluir rutas, nombres, metadatos y contenidos privados. Mantén esos artefactos fuera de Git.
- Si se divulga una credencial, revócala o rótala y comunica el incidente por el canal privado. Eliminar un archivo del último commit no elimina las copias anteriores.

Las incidencias se evalúan sobre la beta más reciente y la rama principal.

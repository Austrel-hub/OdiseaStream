# Distribución de Windows x64

[Instalador y guía](../README.md) · [Historial de compilación](https://github.com/Austrel-hub/OdiseaStream/actions/workflows/windows.yml) · [Compilación de FFmpeg](https://github.com/Austrel-hub/OdiseaStream/actions/runs/51107246943)

## Entorno y componentes

El instalador Inno Setup de v0.1.0-beta.3 toma el programa y la receta del mismo commit. Antes de crear el instalador y después de instalarlo se comprueban las huellas del [código probado](beta3.sha256). El identificador de instalación es el mismo que en la beta.2 para permitir la actualización en la misma carpeta. El ejecutable de inicio se compila en C con el runtime estático de MSVC. Resuelve la carpeta desde su propio ejecutable e inicia el intérprete aislado con la interfaz gráfica.

| Componente | Distribución |
| --- | --- |
| CPython 3.13.17 x64, Tcl/Tk | Entorno local con rutas de importación delimitadas por python313._pth. Excluye paquetes de usuario y pip. |
| python-vlc 3.0.21203 | Enlace Python incluido como código fuente. Se verifica la huella del wheel. |
| VideoLAN VLC 3.0.24 x64 | libVLC, libvlccore y complementos. Se valida el ZIP con la huella del [manifiesto de WinGet](https://github.com/microsoft/winget-pkgs/blob/master/manifests/v/VideoLAN/VLC/3.0.24/VideoLAN.VLC.installer.yaml). |
| FFmpeg 8.1.3 | Compilación MinGW-w64 sin red y con codificadores y multiplexores seleccionados para el motor y sus pruebas. El motor conserva su prioridad para un FFmpeg de sistema disponible en PATH. |
| Muestra dual | Se genera durante la construcción usando el FFmpeg del paquete. Incluye dos servicios sintéticos de seis segundos. |

Los archivos fuente de FFmpeg y VLC se adjuntan al [release](https://github.com/Austrel-hub/OdiseaStream/releases/tag/v0.1.0-beta.3). La carpeta instalada contiene las licencias y el inventario SHA-256 de los archivos empaquetados. La opción de transmisión física requiere software y equipo externos.

## Repetir la construcción

Desde un clon con GitHub CLI y autorización para ejecutar flujos en el repositorio, inicia la [compilación de FFmpeg](../.github/workflows/ffmpeg.yml) en la rama main.

```powershell
gh workflow run ffmpeg.yml --ref main
gh run list --workflow ffmpeg.yml --limit 3
```

Identifica la ejecución propia y usa su número como entrada del [flujo de Windows](../.github/workflows/windows.yml). Sustituye los marcadores por los identificadores devueltos.

```powershell
gh workflow run windows.yml --ref main -f ffmpeg=ID_FFMPEG
gh run list --workflow windows.yml --limit 3
gh run watch ID_WINDOWS --exit-status
gh run download ID_WINDOWS -n OdiseaStream-Windows-x64 -D dist
```

La receta comprueba el repositorio, evento, flujo y rama del artefacto de FFmpeg. El proceso termina antes de exportar el instalador si falla la validación. Publicar los binarios es una acción separada. Los artefactos de integración son temporales. Si caducan, vuelve a ejecutar ambos flujos. Los compiladores y la imagen del agente pueden cambiar y producir huellas diferentes.

## Validación del binario

[validar.ps1](validar.ps1) se ejecuta en un agente desechable de Windows Server 2025 x64. Reduce PATH a directorios del sistema y retira las variables de entorno externas de Python, VLC y Tcl/Tk. La máquina conserva conectividad del sistema. Esta prueba verifica la resolución local de dependencias, sin simular un corte de red.

1. Instala silenciosamente en una carpeta nueva con espacios y acentos.
2. Comprueba que Python, Tk, el enlace VLC, libVLC y FFmpeg se cargan desde la instalación.
3. Ejecuta ocho controles de componentes, decodifica TS simples y dobles y prueba creación, visor PSI/SI, selección, vídeo y cancelación.
4. Ejecuta el piloto corto de control simulado. Comprueba cierre y cambio de programa.
5. Inicia el lanzador y comprueba que la ventana de OdiseaStream responde y se cierra.
6. Desinstala y comprueba que desaparecen el lanzador y el intérprete y se conserva el archivo de usuario de prueba.
7. Instala el ejecutable publicado de beta.2, con SHA-256 verificado, y lo actualiza con la beta.3 en la misma carpeta. Revisa el registro, las cuatro huellas y un archivo de usuario.
8. Genera dos servicios 1080p y prueba 120 segundos activos con cambios cada ocho segundos. Exige al menos diez cambios confirmados y tres cierres de VLC. Comprueba que se observó el auxiliar en espera y la primera carga tras una renovación. Desinstala la actualización y vuelve a verificar el archivo de usuario.

Windows 10 y 11 x64 son los destinos previstos. El ensayo automático se ejecutó en la imagen indicada. No se repitió la campaña de 90 minutos con este instalador. El paquete carece de firma Authenticode.

$ErrorActionPreference='Stop'
$installer=(Get-Item dist/*-Setup.exe).FullName
$beta2=(Get-Item anterior/*-Setup.exe).FullName
$expected=Get-Content windows/beta3.sha256
function Test-Installation([string]$dir) {
    foreach ($entry in $expected) {
        $digest,$file=$entry -split '  '
        if ((Get-FileHash -LiteralPath (Join-Path $dir $file)).Hash -ne $digest) {throw "Difiere $file"}
    }
    $key=Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\{F11BC5FA-3890-4243-B8CB-3593E68FD439}_is1'
    if ($key.DisplayVersion -ne '0.1.0-beta.3' -or $key.InstallLocation.TrimEnd('\') -ne $dir) {throw 'Registro incorrecto'}
    Write-Host "Versión y cuatro huellas verificadas en $dir"
}
function Install-TestPackage([string]$exe,[string]$dir) {
    $p=Start-Process -FilePath $exe -ArgumentList "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /SP- /DIR=""$dir""" -Wait -PassThru -WindowStyle Hidden
    if ($p.ExitCode -ne 0) {throw "Error de instalación $($p.ExitCode)"}
}
function Remove-TestPackage([string]$dir) {
    $p=Start-Process -FilePath "$dir\unins000.exe" -ArgumentList '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART' -Wait -PassThru -WindowStyle Hidden
    if($p.ExitCode -or (Test-Path "$dir\OdiseaStream.exe") -or (Test-Path "$dir\runtime\python.exe") -or (Get-Content "$dir\conservar.txt" -Raw).Trim() -ne 'contenido de prueba'){throw 'Error de desinstalación'}
}
$target=Join-Path $env:RUNNER_TEMP "OdiseaStream prueba á $([guid]::NewGuid())"
$env:PATH="$env:SystemRoot\System32;$env:SystemRoot"
foreach($name in 'PYTHONPATH','PYTHONHOME','VLC_PLUGIN_PATH','PYTHON_VLC_LIB_PATH','PYTHON_VLC_MODULE_PATH','TK_LIBRARY','TCL_LIBRARY') {
    Remove-Item -LiteralPath ('Env:'+ $name) -ErrorAction SilentlyContinue
}
Install-TestPackage $installer $target
Test-Installation $target
Push-Location $target
try {
    Set-Content -LiteralPath 'conservar.txt' -Value 'contenido de prueba'
    $py=Join-Path $target 'runtime\python.exe'
    & $py -I -B -c "import motor,sys,tkinter,os; from OdiseaStream import vlc; from pathlib import Path; base=Path.cwd(); assert Path(os.environ['PYTHON_VLC_LIB_PATH']).resolve().is_relative_to(base); print(sys.version,motor.ffmpeg(),vlc.libvlc_get_version()); assert all(Path(x).resolve().is_relative_to(base) for x in (motor.ffmpeg(),tkinter.__file__,vlc.__file__,sys.executable)); assert vlc.libvlc_get_version().startswith(b'3.0.24')"
    if($LASTEXITCODE){throw 'Dependencias externas'}
    foreach($test in 'probar_componentes.py','probar_ts.py','probar_interfaz.py'){
        & $py -I -B -X utf8 $test
        if($LASTEXITCODE){throw $test}
    }
    & $py -I -B -X utf8 pruebas/ensayo.py piloto ensayo_ci
    if($LASTEXITCODE){throw 'Falló el piloto'}
    $s = Get-Content pruebas/ensayo_ci/estado.json -Raw | ConvertFrom-Json
    if(!$s.cierre_limpio -or $s.estado -ne 'COMPLETADO' -or $s.contadores.cambios -lt 1){throw 'Piloto incompleto'}
    $s.contadores
    $p=Start-Process -FilePath "$target\OdiseaStream.exe" -PassThru -WindowStyle Hidden
    if(!$p.WaitForExit(15000) -or $p.ExitCode){throw 'Error de lanzador'}
    $deadline=(Get-Date).AddSeconds(30)
    do {
        Start-Sleep -Seconds 1
        $gui=Get-Process pythonw -ErrorAction SilentlyContinue | Where-Object {$_.Path -eq "$target\runtime\pythonw.exe" -and $_.MainWindowTitle -eq 'OdiseaStream'}
    } until($gui -or (Get-Date) -gt $deadline)
    if(!$gui -or !$gui.Responding){throw 'Interfaz no disponible'}
    if(!$gui.CloseMainWindow() -or !$gui.WaitForExit(15000)){throw 'Error de cierre'}
} finally { Pop-Location }
Remove-TestPackage $target
$upgrade=Join-Path $env:RUNNER_TEMP "OdiseaStream actualización $([guid]::NewGuid())"
Install-TestPackage $beta2 $upgrade
Set-Content "$upgrade\conservar.txt" -Value 'contenido de prueba'
if ((Get-FileHash "$upgrade\vlc_windows.py").Hash -ne '911a18978c30cec5e0d92bb77a04c5c8fdb3287d881023e63d6138038e3b4e61'){throw 'Falta la beta.2'}
Install-TestPackage $installer $upgrade
Test-Installation $upgrade
if ((Get-Content "$upgrade\conservar.txt" -Raw).Trim() -ne 'contenido de prueba'){throw 'Datos alterados al actualizar'}
Push-Location $upgrade
try {
    $py=Join-Path $upgrade 'runtime\python.exe'
    & $py -I -B -X utf8 pruebas/preparar_fullhd.py
    if($LASTEXITCODE){throw 'No se pudo generar el TS Full HD'}
    $env:ENSAYO_CAMBIOS='120'
    $env:INTERVALO_CAMBIO='8'
    & $py -I -B -X utf8 pruebas/ensayo.py piloto cambios_ci
    if($LASTEXITCODE) {
        Get-Content pruebas/cambios_ci/consola.log -Tail 12
        throw 'Falló el ensayo Full HD'
    }
    $s=Get-Content pruebas/cambios_ci/estado.json -Raw | ConvertFrom-Json
    $confirmadas=@(Select-String -Path pruebas/cambios_ci/eventos.log -Pattern 'Imagen confirmada')
    if(!$s.cierre_limpio -or $s.activo_s -lt 120 -or $s.contadores.cambios -lt 10 -or $s.contadores.cambios -ne $confirmadas.Count -or $s.contadores.cierres_vlc -lt 3){throw 'Ensayo Full HD incompleto'}
    $esperas=@(Import-Csv pruebas/cambios_ci/muestras.csv -Delimiter ';' | Where-Object {[int]$_.espera -gt 0})
    if(!$esperas.Count -or !(Select-String pruebas/cambios_ci/eventos.log -Pattern 'Primera carga del auxiliar')){throw 'Falta evidencia de precarga y renovación'}
    Write-Host "Muestras con auxiliar en espera: $($esperas.Count)"
    $s.contadores | ConvertTo-Json -Compress
    $confirmadas.Line
    Write-Host "Actualización y ensayo Full HD completados"
} finally { Pop-Location }
Remove-TestPackage $upgrade
Get-ChildItem dist -File | Get-FileHash -Algorithm SHA256 | ForEach-Object { $_.Hash.ToLower()+'  '+(Split-Path -Leaf $_.Path) } | Set-Content dist/SHA256-Windows.txt -Encoding ascii

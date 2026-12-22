$ErrorActionPreference='Stop'
$installer=(Get-Item dist/*-Setup.exe).FullName
$target=Join-Path $env:RUNNER_TEMP "OdiseaStream prueba á $([guid]::NewGuid())"
$env:PATH="$env:SystemRoot\System32;$env:SystemRoot"
foreach($name in 'PYTHONPATH','PYTHONHOME','VLC_PLUGIN_PATH','PYTHON_VLC_LIB_PATH','PYTHON_VLC_MODULE_PATH','TK_LIBRARY','TCL_LIBRARY') {
    Remove-Item -LiteralPath ('Env:'+ $name) -ErrorAction SilentlyContinue
}
$proc=Start-Process -FilePath $installer -ArgumentList "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /SP- /DIR=""$target""" -Wait -PassThru -WindowStyle Hidden
if($proc.ExitCode -ne 0){throw "Instalación fallida $($proc.ExitCode)"}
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
$p=Start-Process -FilePath "$target\unins000.exe" -ArgumentList '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART' -Wait -PassThru -WindowStyle Hidden
if($p.ExitCode -or (Test-Path "$target\OdiseaStream.exe") -or (Test-Path "$target\runtime\python.exe") -or !(Test-Path "$target\conservar.txt")){throw 'Error de desinstalación'}
Get-ChildItem dist -File | Get-FileHash -Algorithm SHA256 | ForEach-Object { $_.Hash.ToLower()+'  '+(Split-Path -Leaf $_.Path) } | Set-Content dist/SHA256-Windows.txt -Encoding ascii

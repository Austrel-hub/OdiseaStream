from pathlib import Path
import json,sys,csv,statistics,html,collections
def report(d):
    status=json.loads((d/'estado.json').read_text(encoding='utf8'))
    data=list(csv.DictReader((d/'muestras.csv').open(encoding='utf8'),delimiter=';'))
    groups=collections.defaultdict(list)
    for row in data:
        if row['modo']=='tx':groups[row['fase']].append(row)
    results=[]
    for phase,rows in groups.items():
        if phase=='preparación':continue
        def col(k):return [float(x[k]) for x in rows if x[k]!='']
        def drift(k):
            vals=col(k)
            if len(vals)<60:return None
            return round(statistics.median(vals[-24:])-statistics.median(vals[6:30]),2)
        results.append(dict(fase=phase,muestras=len(rows),programas=sorted(set(x['programa'] for x in rows)),memoria_pico=max(col('privados_MB')),
                            memoria_delta=drift('privados_MB'),handles_delta=drift('handles'),GDI_delta=drift('GDI'),USER_delta=drift('USER'),
                            temporizadores=max(col('timers')),cola=max(col('cola')),cpu_mediana=round(statistics.median(col('CPU_nucleo')),2),
                            muestras_video=sum(x>0 for x in col('mostrados')),muestras_audio=sum(x>0 for x in col('dec_audio'))))
    (d/'resumen.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf8')
    doc=['<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>OdiseaStream · Estabilidad</title><style>body{font:16px/1.5 system-ui;background:#f1f5f7;color:#163047;margin:auto;max-width:980px;padding:22px}header,article{border-radius:14px;padding:20px;margin:12px 0;background:white}header{background:#143449;color:white}h1,h2{margin:3px 0}small{letter-spacing:2px}td{padding:6px 16px;border-bottom:1px solid #ddd}a{color:#006078}</style><header><small>ODISEASTREAM · v0.1.0-beta.3</small><h1>Estabilidad en Windows</h1>']
    doc.append(f"{status['estado']} · {status.get('activo_s',0)/3600:.3f} horas de prueba activa · VLC {status.get('version_VLC','')}</header>")
    doc.append('<a href="estado.json">Estado</a> · <a href="muestras.csv">Muestras</a> · <a href="eventos.log">Eventos</a> · <a href="consola.log">Consola</a>')
    counts=status.get('contadores',{})
    doc.append(f"<article><h2>Control simulado</h2>{counts.get('cambios',0)} cambios de servicio · {counts.get('bucles',0)} vueltas de reproducción · {counts.get('fallos_inducidos_recuperados',0)} fallos inducidos recuperados · Pausa máxima de Tk de {status.get('pausa_max_s','?')} s</article>")
    if any((x['handles_delta'] or 0)>100 for x in results):
        doc.append('<article style="border-left:5px solid #cc8025"><h2>Observación sobre recursos de Windows</h2>Los identificadores abiertos aumentaron durante los cambios de servicio. El cierre de la sesión libera los recursos del proceso. Consultar el <a href="../../docs/validacion.md">informe de seguimiento</a> antes de extrapolar a operación continua.</article>')
    rows_all=[row for row in data if row['modo']=='tx' and row['fase']!='preparación']
    if counts.get('cierres_vlc'):
        doc.append(f'<article style="border-left:5px solid #037771"><h2>Vida útil del reproductor</h2>{counts["cierres_vlc"]} procesos VLC cerrados con código 0. Se renueva el auxiliar al completar cuatro cargas, justo antes de la siguiente. Los totales incluyen la interfaz, el auxiliar activo y el auxiliar en espera cuando existe. <a href="cierres.log">Consultar cierres</a></article>')
    if len(rows_all)>1:
        charts=[('handles','Identificadores de Windows · interfaz + VLC'),('gui','Identificadores de la interfaz'),('vlc','Identificadores del auxiliar VLC'),('privados_MB','Memoria privada en MiB · interfaz + VLC')]
        if 'espera' in rows_all[0]:
            charts.insert(3, ('espera', 'Identificadores del auxiliar en espera'))
        for k,title in charts:
            series=[float(row[k]) for row in rows_all]
            points=' '.join(f'{i*880/(len(series)-1):.1f},{115-v*107/max(1,max(series)):.1f}' for i,v in enumerate(series))
            doc.append(f'<article><h2>{title}</h2>De {series[0]:g} a {series[-1]:g} · Máximo {max(series):g}<svg viewBox="0 0 880 120" width="100%" role="img" aria-label="{title} por muestra en orden cronológico"><polyline points="{points}" fill="none" stroke="#037771" stroke-width="2"/></svg>Inicio → fin · {len(series)} muestras en transmisión simulada</article>')
    for x in results:
        doc.append('<article><h2>'+x['fase'].capitalize()+'</h2><table>')
        for k,label in [('muestras','Muestras en TX'),('programas','Servicios observados'),('memoria_pico','Memoria privada máxima (MiB)'),('memoria_delta','Cambio de memoria (MiB)'),('handles_delta','Cambio de identificadores'),('GDI_delta','Cambio GDI'),('USER_delta','Cambio USER'),('temporizadores','Máximo de temporizadores Tk'),('cola','Máximo de mensajes en cola'),('cpu_mediana','CPU mediana (% de un núcleo)'),('muestras_video','Muestras con imágenes presentadas'),('muestras_audio','Muestras con audio decodificado')]:
            doc.append(f"<tr><td>{label}</td><td>{x[k] if x[k]!=None else 'Sin ventana suficiente'}</td></tr>")
        doc.append('</table></article>')
    doc.append('<p>Los cambios comparan las medianas de 24 muestras de cada extremo tras descartar las seis iniciales. Sin salida física de audio ni emisión RF.</p></html>')
    (d/'Resultados.html').write_text(''.join(doc),encoding='utf8')
if __name__=='__main__':report(Path(sys.argv[1]))
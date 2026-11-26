import os, re, hashlib, csv, io, secrets, threading, time as walltime
from datetime import datetime, date, time
from collections import Counter, defaultdict
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, Response, abort, jsonify
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import select
from openpyxl import load_workbook
app=Flask(__name__)
app.secret_key=os.getenv('SECRET_KEY') or secrets.token_hex(32)
url=os.getenv('DATABASE_URL','sqlite:///casino.db')
if url.startswith(('postgres://','postgresql://')): url='postgresql+psycopg://'+url.split('://',1)[1]
app.config.update(SQLALCHEMY_DATABASE_URI=url,MAX_CONTENT_LENGTH=25*1024*1024,SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Lax',SESSION_COOKIE_SECURE=bool(os.getenv('RENDER')))
db=SQLAlchemy(app)
class Entry(db.Model):
 id=db.Column(db.Integer,primary_key=True)
 fingerprint=db.Column(db.String(64),unique=True,nullable=False)
 name=db.Column(db.String(300)); rut=db.Column(db.String(40)); card=db.Column(db.String(80)); kind=db.Column(db.String(150)); company=db.Column(db.String(300)); event=db.Column(db.String(150)); source=db.Column(db.String(300)); day=db.Column(db.Date,index=True,nullable=False); clock=db.Column(db.String(20)); service=db.Column(db.String(20),index=True,nullable=False)
with app.app_context(): db.create_all()
SERVICES=['DESAYUNO','ALMUERZO','CENA']
FIELDS=['name','rut','card','kind','company','event','source','day','clock','service']
HEAD=['Cardholder Name','National Id RUT','Event Card Number','Personnel Type','Company','Event Type','Event Source','Occurrence','Time','Servicios']
def clean(v): return '' if v is None else str(v).strip()
def csrf():
 if not secrets.compare_digest(session.get('csrf',''),request.form.get('csrf','')) or not session.get('csrf'): abort(400)
@app.context_processor
def ctx():
 if 'csrf' not in session: session['csrf']=secrets.token_hex(24)
 return dict(csrf=session['csrf'],services=SERVICES)
def protected(f):
 @wraps(f)
 def inner(*a,**k):
  if not session.get('auth'): return redirect(url_for('login'))
  return f(*a,**k)
 return inner
@app.route('/login',methods=['GET','POST'])
def login():
 if request.method=='POST':
  csrf(); password=os.getenv('ADMIN_PASSWORD')
  if password and secrets.compare_digest(request.form.get('password',''),password): session.clear();session['auth']=True;return redirect(url_for('dashboard'))
  flash('Clave incorrecta o ADMIN_PASSWORD no configurada.')
 return render_template('login.html')
@app.post('/logout')
def logout(): csrf();session.clear();return redirect(url_for('login'))
def filtered():
 q=select(Entry); start=request.args.get('start','');end=request.args.get('end','');service=request.args.get('service','');company=request.args.get('company','');search=request.args.get('q','')
 for val,op in [(start,lambda d: Entry.day>=d),(end,lambda d: Entry.day<=d)]:
  if val:
   try:q=q.where(op(date.fromisoformat(val)))
   except ValueError:abort(400)
 if service in SERVICES:q=q.where(Entry.service==service)
 if company:q=q.where(Entry.company==company)
 if request.args.get('aramark')=='exclude':
  q=q.where(db.or_(Entry.company.is_(None), ~Entry.company.ilike('%aramark%')))
 if search:q=q.where(db.or_(Entry.name.ilike('%'+search+'%'),Entry.rut.ilike('%'+search+'%')))
 return q
@app.get('/')
@protected
def dashboard():
 rows=db.session.scalars(filtered()).all(); totals=Counter(x.service for x in rows); days=defaultdict(Counter); hours=defaultdict(Counter); companies=Counter(); kinds=Counter(); gates=Counter(); people=set(); repeats=Counter(); missing=0
 for x in rows:
  days[str(x.day)][x.service]+=1;companies[x.company or 'Sin empresa']+=1;kinds[x.kind or 'Sin información']+=1;gates[x.source or 'Sin información']+=1
  if x.clock:hours[x.clock[:2]][x.service]+=1
  else:missing+=1
  if x.rut:people.add(x.rut);repeats[(x.rut,x.day,x.service)]+=1
 n=len(rows); conclusions=[]
 if n:
  top=max(totals,key=totals.get); conclusions.append(f'{top.title()} concentra {totals[top]/n:.1%} de los registros ({totals[top]:,}).')
  peak=max(days,key=lambda d:sum(days[d].values()));conclusions.append(f'El día de mayor demanda fue {peak}, con {sum(days[peak].values()):,} registros. Promedio por día registrado: {n/len(days):,.1f}.')
  for s in SERVICES:
   if any(v[s] for v in hours.values()):
    h=max(hours,key=lambda h:hours[h][s]);conclusions.append(f'{s.title()}: mayor concentración histórica entre {h}:00 y {h}:59 ({hours[h][s]:,} ingresos acumulados).')
  c,num=companies.most_common(1)[0];conclusions.append(f'{c} concentra {num/n:.1%} de los registros. {sum(v-1 for v in repeats.values() if v>1):,} registros adicionales por mismo RUT, fecha y servicio requieren revisión, no se descuentan automáticamente.')
  conclusions.append(f'{missing:,} registros sin hora quedan fuera del análisis horario. Los accesos son una aproximación al consumo, no una confirmación de entrega de raciones.')
 dates=sorted(days); hs=[f'{i:02}' for i in range(24)]
 charts=[dict(title='Evolución diaria · Total de accesos',labels=dates,series={'TOTAL':[sum(days[d].values()) for d in dates]}),dict(title='Evolución diaria por servicio',labels=dates,series={s:[days[d][s] for d in dates] for s in SERVICES}),dict(title='Demanda por hora',labels=hs,series={s:[hours[h][s] for h in hs] for s in SERVICES})]
 return render_template('dashboard.html',n=n,totals=totals,people=len(people),days=len(days),charts=charts,companies=companies.most_common(12),kinds=kinds.most_common(),gates=gates.most_common(),conclusions=conclusions,choices=db.session.scalars(select(Entry.company).distinct().order_by(Entry.company)).all())
# One background import per instance; database records are committed atomically.
_jobs={}
_job_lock=threading.Lock()
def update_job(job, **values):
 with _job_lock: _jobs[job].update(values)
def run_import(job, payload):
 with app.app_context():
  added=duplicate=invalid=0; errors=[]; wb=None; processed=0
  try:
   update_job(job,stage='Leyendo Excel',percent=None)
   wb=load_workbook(io.BytesIO(payload),read_only=True,data_only=True); sheet=wb.active; it=sheet.values
   header=[clean(v).casefold() for v in next(it)]; idx=[header.index(h.casefold()) for h in HEAD]
   total=max(0,(sheet.max_row or 1)-1) or None
   update_job(job,stage='Consultando registros existentes',total=total)
   seen=set(db.session.scalars(select(Entry.fingerprint)).all())
   for i,r in enumerate(it,2):
    processed=i-1
    if any(v is not None for v in r):
     try:
      vals=[r[j] if j<len(r) else None for j in idx]; d=vals[7]; t=vals[8]; d=d.date() if isinstance(d,datetime) else d if isinstance(d,date) else date.fromisoformat(clean(d)); s=clean(vals[9]).upper()
      if s not in SERVICES:raise ValueError('Servicio no reconocido')
      if t is not None: t=t.time() if isinstance(t,datetime) else t; t=time.fromisoformat(clean(t)).strftime('%H:%M:%S')
      data=dict(zip(FIELDS,[clean(v) for v in vals[:7]]+[d,t or '',s]));data['rut']=re.sub(r'[^0-9Kk]','',data['rut']).upper()
      if data['event'] and data['event'].casefold()!='door access granted':raise ValueError('Evento no corresponde a acceso concedido')
      key=hashlib.sha256(repr(tuple(data.values())).encode()).hexdigest()
      if key in seen:duplicate+=1
      else:seen.add(key);db.session.add(Entry(fingerprint=key,**data));added+=1
     except (ValueError,TypeError,IndexError) as e:
      invalid+=1
      if len(errors)<10:errors.append(f'Fila {i}: {e}')
    if processed%100==0:
     update_job(job,stage='Procesando filas',processed=processed,percent=min(99,int(processed*100/total)) if total else None,added=added,duplicate=duplicate,invalid=invalid)
   update_job(job,stage='Guardando en base de datos',processed=processed,total=processed,percent=99,added=added,duplicate=duplicate,invalid=invalid)
   db.session.commit()
   update_job(job,status='done',stage='Importación completada',percent=100,errors=errors,finished=walltime.time())
  except Exception as e:
   db.session.rollback(); app.logger.warning('Importación fallida: %s',type(e).__name__)
   update_job(job,status='error',stage='No se completó la importación. Verifica encabezados, formato y conexión. No se guardaron cambios de esta carga.',finished=walltime.time())
  finally:
   if wb:wb.close()
@app.route('/importar',methods=['GET','POST'])
@protected
def importar():
 if request.method=='GET':return render_template('import.html')
 csrf();f=request.files.get('file')
 if not f or not f.filename.lower().endswith('.xlsx'):return jsonify(error='Selecciona un archivo .xlsx'),400
 payload=f.read()
 with _job_lock:
  for k,v in list(_jobs.items()):
   if v.get('finished',float('inf'))<walltime.time()-3600:del _jobs[k]
  if any(v['status']=='running' for v in _jobs.values()):return jsonify(error='Ya hay una importación en curso. Intenta nuevamente cuando termine.'),409
  job=secrets.token_urlsafe(24);_jobs[job]=dict(status='running',stage='Preparando importación',percent=None,processed=0,total=None,added=0,duplicate=0,invalid=0,owner=session['csrf'])
 threading.Thread(target=run_import,args=(job,payload),daemon=True).start()
 return jsonify(job=job),202
@app.get('/importar/progreso/<job>')
@protected
def import_progress(job):
 with _job_lock:
  info=_jobs.get(job)
  if not info or info['owner']!=session.get('csrf'):return jsonify(error='Importación no disponible. Revisa los registros antes de reintentar.'),404
  result={k:v for k,v in info.items() if k!='owner'}
 response=jsonify(result);response.headers['Cache-Control']='no-store';return response
@app.get('/registros')
@protected
def records():
 page=request.args.get('page',1,type=int); p=db.paginate(filtered().order_by(Entry.day.desc(),Entry.id.desc()),page=max(1,page),per_page=50,error_out=False)
 return render_template('records.html',p=p,choices=db.session.scalars(select(Entry.company).distinct().order_by(Entry.company)).all())
@app.post('/eliminar/<int:id>')
@protected
def delete(id):csrf();db.session.delete(db.get_or_404(Entry,id));db.session.commit();flash('Registro eliminado');return redirect(url_for('records'))
@app.get('/exportar')
@protected
def export():
 out=io.StringIO();w=csv.writer(out,delimiter=';');w.writerow(HEAD)
 for x in db.session.scalars(filtered().order_by(Entry.day)):
  vals=[str(getattr(x,k) or '') for k in FIELDS];w.writerow(["'"+v if v.startswith(('=','+','-','@','\t','\r')) else v for v in vals])
 return Response('\ufeff'+out.getvalue(),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename=consumos.csv'})
if __name__=='__main__':app.run(port=8000)

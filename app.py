import os, re, hashlib, csv, io, secrets, threading, time as walltime
from datetime import datetime, date, time
from collections import Counter, defaultdict
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, Response, abort, jsonify
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import select, delete as sql_delete, func, Index
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from itsdangerous import URLSafeTimedSerializer, BadSignature
from openpyxl import load_workbook, Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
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
with app.app_context():
 db.create_all()
 # create indexes also for databases provisioned by previous versions
 for name,cols in [('ix_entry_day_id',(Entry.day,Entry.id)),('ix_entry_service_day',(Entry.service,Entry.day)),('ix_entry_company_day',(Entry.company,Entry.day)),('ix_entry_rut_day_service',(Entry.rut,Entry.day,Entry.service))]:
  Index(name,*cols).create(bind=db.engine,checkfirst=True)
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
@app.after_request
def prevent_auth_cache(response):
 if request.endpoint=='static':
  response.headers['Cache-Control']='public, max-age=3600'
 else:
  response.headers['Cache-Control']='no-store, private, max-age=0'
  response.headers['Pragma']='no-cache'
 return response
@app.route('/login',methods=['GET','POST'])
def login():
 if request.method=='POST':
  expected=session.get('csrf','')
  supplied=request.form.get('csrf','')
  if not expected or not secrets.compare_digest(expected.encode('utf-8'),supplied.encode('utf-8')):
   session['csrf']=secrets.token_hex(24)
   return render_template('login.html',login_error='La sesión de seguridad caducó o el navegador no guardó la cookie. Vuelve a ingresar la clave. Si se repite, abre la dirección HTTPS directamente en Chrome o Safari y permite las cookies.'), 200
  password=os.getenv('ADMIN_PASSWORD')
  if password and secrets.compare_digest(request.form.get('password','').encode('utf-8'),password.encode('utf-8')):
   session.clear();session['auth']=True;session['csrf']=secrets.token_hex(24);return redirect(url_for('dashboard'),code=303)
  return render_template('login.html',login_error='Clave incorrecta o ADMIN_PASSWORD no configurada.')
 if session.get('auth'):return redirect(url_for('dashboard'))
 return render_template('login.html')
@app.post('/logout')
def logout(): csrf();session.clear();return redirect(url_for('login'))
FILTER_KEYS=('start','end','service','company','aramark','q')
def filtered(args=None):
 args=request.args if args is None else args
 q=select(Entry); start=args.get('start','');end=args.get('end','');service=args.get('service','');company=args.get('company','');search=args.get('q','')
 for val,op in [(start,lambda d: Entry.day>=d),(end,lambda d: Entry.day<=d)]:
  if val:
   try:q=q.where(op(date.fromisoformat(val)))
   except ValueError:abort(400)
 if service in SERVICES:q=q.where(Entry.service==service)
 if company:q=q.where(Entry.company==company)
 if args.get('aramark')=='exclude':
  q=q.where(db.or_(Entry.company.is_(None), ~Entry.company.ilike('%aramark%')))
 if search:q=q.where(db.or_(Entry.name.ilike('%'+search+'%'),Entry.rut.ilike('%'+search+'%')))
 return q
@app.get('/')
@protected
def dashboard():
 base=filtered().with_only_columns(Entry.day,Entry.service,Entry.clock,Entry.company,Entry.kind,Entry.source,Entry.rut).subquery()
 c=base.c
 def grouped(*cols):
  return db.session.execute(select(*cols,func.count()).select_from(base).group_by(*cols)).all()
 totals=Counter(); days=defaultdict(Counter); hours=defaultdict(Counter)
 for d,service,count in grouped(c.day,c.service):
  days[str(d)][service]=count;totals[service]+=count
 hour=func.substr(c.clock,1,2)
 for h,service,count in grouped(hour,c.service):
  if h:hours[h][service]=count
 def counts(col,label):
  key=func.coalesce(func.nullif(col,''),label)
  return Counter(dict(grouped(key)))
 companies=counts(c.company,'Sin empresa');kinds=counts(c.kind,'Sin información');gates=counts(c.source,'Sin información')
 people,missing=db.session.execute(select(func.count(func.distinct(func.nullif(c.rut,''))),func.count().filter(db.or_(c.clock.is_(None),c.clock==''))).select_from(base)).one()
 repeated=select((func.count()-1).label('extra')).select_from(base).where(c.rut.is_not(None),c.rut!='').group_by(c.rut,c.day,c.service).having(func.count()>1).subquery()
 extra=db.session.scalar(select(func.coalesce(func.sum(repeated.c.extra),0)))
 n=sum(totals.values()); conclusions=[]
 if n:
  top=max(totals,key=totals.get); conclusions.append(f'{top.title()} concentra {totals[top]/n:.1%} de los registros ({totals[top]:,}).')
  peak=max(days,key=lambda d:sum(days[d].values()));conclusions.append(f'El día de mayor demanda fue {peak}, con {sum(days[peak].values()):,} registros. Promedio por día registrado: {n/len(days):,.1f}.')
  for s in SERVICES:
   if any(v[s] for v in hours.values()):
    h=max(hours,key=lambda h:hours[h][s]);conclusions.append(f'{s.title()}: mayor concentración histórica entre {h}:00 y {h}:59 ({hours[h][s]:,} ingresos acumulados).')
  c,num=companies.most_common(1)[0];conclusions.append(f'{c} concentra {num/n:.1%} de los registros. {extra:,} registros adicionales por mismo RUT, fecha y servicio requieren revisión, no se descuentan automáticamente.')
  conclusions.append(f'{missing:,} registros sin hora quedan fuera del análisis horario. Los accesos son una aproximación al consumo, no una confirmación de entrega de raciones.')
 dates=sorted(days); hs=[f'{i:02}' for i in range(24)]
 charts=[dict(title='Evolución diaria · Total de accesos',labels=dates,series={'TOTAL':[sum(days[d].values()) for d in dates]}),dict(title='Evolución diaria por servicio',labels=dates,series={s:[days[d][s] for d in dates] for s in SERVICES}),dict(title='Demanda por hora',labels=hs,series={s:[hours[h][s] for h in hs] for s in SERVICES})]
 tray=tray_summary(request.args)
 charts.extend(tray['charts'])
 return render_template('dashboard.html',tray=tray,n=n,totals=totals,people=people,days=len(days),charts=charts,companies=companies.most_common(12),kinds=kinds.most_common(),gates=gates.most_common(),conclusions=conclusions,choices=db.session.scalars(select(Entry.company).distinct().order_by(Entry.company)).all())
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
   update_job(job,stage='Preparando inserción por lotes',total=total)
   batch=[]
   insert=pg_insert if db.engine.dialect.name=='postgresql' else sqlite_insert
   def flush_batch():
    nonlocal added,duplicate
    if not batch:return
    # Deduplicate inside PostgreSQL using the existing unique fingerprint constraint.
    stmt=insert(Entry.__table__).values(batch).on_conflict_do_nothing(index_elements=['fingerprint']).returning(Entry.id)
    inserted=len(db.session.execute(stmt).all())
    added+=inserted;duplicate+=len(batch)-inserted;batch.clear()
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
      batch.append(dict(fingerprint=key,**data))
     except (ValueError,TypeError,IndexError) as e:
      invalid+=1
      if len(errors)<10:errors.append(f'Fila {i}: {e}')
    if len(batch)>=500:flush_batch()
    if processed%100==0:
     update_job(job,stage='Procesando filas',processed=processed,percent=min(99,int(processed*100/total)) if total else None,added=added,duplicate=duplicate,invalid=invalid)
   flush_batch()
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
 page=request.args.get('page',1,type=int); p=db.paginate(filtered().order_by(Entry.day.desc(),Entry.id.desc()),page=max(1,page),per_page=50,error_out=False,count=False)
 if 'csrf' not in session: session['csrf']=secrets.token_hex(24)
 filters={k:request.args.get(k,'') for k in FILTER_KEYS}
 # Sign the applied filters and the exact scope shown, not the form's unsaved values.
 scope=filtered(filters).with_only_columns(Entry.id).subquery()
 count,max_id=db.session.execute(select(func.count(),func.max(scope.c.id))).one()
 p.total=count
 token=URLSafeTimedSerializer(app.secret_key,salt='bulk-delete-v1').dumps(dict(filters=filters,count=count,max_id=max_id,owner=session['csrf']))
 active=any(filters[k] for k in ('start','end','service','company','q')) or filters['aramark']=='exclude'
 return render_template('records.html',p=p,bulk_count=count,bulk_token=token,bulk_active=active,bulk_filters=filters,choices=db.session.scalars(select(Entry.company).distinct().order_by(Entry.company)).all())
@app.post('/eliminar-masivo')
@protected
def bulk_delete():
 csrf()
 try:
  payload=URLSafeTimedSerializer(app.secret_key,salt='bulk-delete-v1').loads(request.form.get('scope',''),max_age=1800)
 except BadSignature:
  flash('La confirmación caducó o no es válida. Aplica nuevamente los filtros.');return redirect(url_for('records'))
 if payload.get('owner')!=session.get('csrf'):abort(403)
 filters=payload['filters']; back=url_for('records',**{k:v for k,v in filters.items() if v})
 password=os.getenv('ADMIN_PASSWORD')
 if not password or not secrets.compare_digest(request.form.get('password','').encode('utf-8'),password.encode('utf-8')):
  flash('Clave de ingreso incorrecta. No se eliminó ningún registro.');return redirect(back)
 if request.form.get('confirm')!='yes':
  flash('Debes confirmar la eliminación definitiva.');return redirect(back)
 if not payload['count'] or payload['max_id'] is None:
  flash('No existen registros para eliminar.');return redirect(back)
 # Reject invalid selectors rather than silently broadening a destructive query.
 if filters['service'] not in ['',*SERVICES] or filters['aramark'] not in ['', 'include','exclude']:
  abort(400)
 with _job_lock:
  if any(v['status']=='running' for v in _jobs.values()):
   flash('Hay una importación en curso. No se eliminaron registros.');return redirect(back)
  try:
   criteria=filtered(filters).where(Entry.id<=payload['max_id']).whereclause
   result=db.session.execute(sql_delete(Entry).where(criteria).execution_options(synchronize_session=False))
   if result.rowcount!=payload['count']:
    db.session.rollback();flash('Los registros cambiaron desde la confirmación. Revisa el filtro antes de volver a intentar.');return redirect(back)
   db.session.commit()
  except Exception:
   db.session.rollback();app.logger.exception('Error en eliminación masiva');flash('No se pudo completar la eliminación. Revisa los registros.');return redirect(back)
 flash(f'Se eliminaron {result.rowcount:,} registros de forma definitiva.'.replace(',','.'));return redirect(back)
@app.post('/eliminar/<int:id>')
@protected
def delete(id):csrf();db.session.delete(db.get_or_404(Entry,id));db.session.commit();flash('Registro eliminado');return redirect(url_for('records'))
@app.get('/exportar')
@protected
def export():
 out=io.StringIO(newline='');out.write('sep=;\r\n');w=csv.writer(out,delimiter=';',lineterminator='\r\n');w.writerow(HEAD)
 for x in db.session.execute(filtered().with_only_columns(*(getattr(Entry,k) for k in FIELDS)).order_by(Entry.day,Entry.id).execution_options(yield_per=1000)):
  vals=[str(v or '') for v in x];w.writerow(["'"+v if v.startswith(('=','+','-','@','\t','\r')) else v for v in vals])
 return Response('\ufeff'+out.getvalue(),content_type='text/csv; charset=utf-8',headers={'Content-Disposition':'attachment; filename=consumos.csv'})
@app.get('/exportar-excel')
@protected
def export_excel():
 wb=Workbook(write_only=True); ws=wb.create_sheet('Consumos')
 ws.freeze_panes='A2'
 for i,width in enumerate([38,19,23,24,40,26,38,15,14,18],1):
  ws.column_dimensions[get_column_letter(i)].width=width
 header=[]
 for label in HEAD:
  cell=WriteOnlyCell(ws,value=label);cell.font=Font(bold=True,color='FFFFFF');cell.fill=PatternFill('solid',fgColor='B42318');cell.alignment=Alignment(wrap_text=True);header.append(cell)
 ws.append(header); count=1
 for x in db.session.execute(filtered().with_only_columns(*(getattr(Entry,k) for k in FIELDS)).order_by(Entry.day,Entry.id).execution_options(yield_per=1000)):
  row=[]
  for key,val in zip(FIELDS,x):
   cell=WriteOnlyCell(ws,value=val if val is not None else '')
   if key=='day':cell.number_format='dd/mm/yyyy'
   else:cell.data_type='s';
   if key in ('rut','card'):cell.number_format='@'
   row.append(cell)
  ws.append(row);count+=1
 ws.auto_filter.ref=f'A1:J{count}'
 out=io.BytesIO();wb.save(out)
 return Response(out.getvalue(),mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename=consumos.xlsx'})
from trays import install as install_trays, migrate_supervisors
tray_summary=install_trays(app,db,protected,csrf,SERVICES)
with app.app_context():
 db.create_all()
 migrate_supervisors(db)
if __name__=='__main__':app.run(port=8000)

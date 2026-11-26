from cross import analyze,rut,day
from flask import render_template, request, redirect, url_for, flash, Response, abort
from sqlalchemy import select
from openpyxl import load_workbook
from datetime import date
import csv,io

def register(app,db,Entry,protected,csrf,clean):
 class Census(db.Model):
  id=db.Column(db.Integer,primary_key=True); day=db.Column(db.Date,index=True,nullable=False); rut=db.Column(db.String(40),index=True,nullable=False); company=db.Column(db.Text); gerencia=db.Column(db.Text); co=db.Column(db.Text); area=db.Column(db.Text); room=db.Column(db.Text); bed=db.Column(db.Text); worker_id=db.Column(db.Text); shift=db.Column(db.Text)
 class CensusDay(db.Model):
  day=db.Column(db.Date,primary_key=True); occupied=db.Column(db.Integer,nullable=False); invalid=db.Column(db.Integer,nullable=False)
 with app.app_context():db.create_all()
 @app.route('/censos',methods=['GET','POST'])
 @protected
 def censos():
  if request.method=='POST':
   csrf(); f=request.files.get('file'); wb=None
   try:
    if not f or not f.filename.lower().endswith('.xlsx'):raise ValueError('Selecciona un XLSX')
    wb=load_workbook(f.stream,read_only=True,data_only=True); it=wb.active.values; h=[clean(x).casefold() for x in next(it)]; fields=['Dia','Rut','Empresa','Gerencia','CO MEL','AREA','Lugar','Cama','Id','Turno','Camas Ocupdas']; idx=[h.index(x.casefold()) for x in fields]; batches={}; stats={}
    for i,row in enumerate(it,2):
     if not any(x is not None for x in row):continue
     v=[row[j] for j in idx]; d=day(v[0]); batches.setdefault(d,[]); st=stats.setdefault(d,[0,0]); occ=clean(v[-1]);
     if occ not in ('0','1'):raise ValueError(f'Ocupación inválida en fila {i}')
     if occ=='0':continue
     st[0]+=1; r=rut(v[1]);
     if not r:st[1]+=1;continue
     batches[d].append(dict(day=d,rut=r,**dict(zip(['company','gerencia','co','area','room','bed','worker_id','shift'],map(clean,v[2:-1])))))
    if not batches:raise ValueError('Archivo sin fechas')
    for d,items in batches.items():
     db.session.query(Census).filter_by(day=d).delete(); db.session.execute(db.insert(Census),items) if items else None
     db.session.merge(CensusDay(day=d,occupied=stats[d][0],invalid=stats[d][1]))
    db.session.commit();flash(f'Censo actualizado: {len(batches)} fechas, {sum(len(x) for x in batches.values())} filas ocupadas con RUT; {sum(x[1] for x in stats.values())} sin RUT utilizable.')
   except Exception as e:db.session.rollback();flash('No se importó el censo. '+(str(e) if isinstance(e,ValueError) else 'Verifica formato y conexión.'))
   finally:
    if wb:wb.close()
   return redirect(url_for('censos'))
  return render_template('census.html',days=db.session.scalars(select(CensusDay).order_by(CensusDay.day.desc())).all())
 def result():
  qs=[select(Entry),select(Census),select(CensusDay)]; models=[Entry,Census,CensusDay]
  for key in ['start','end']:
   if request.args.get(key):
    try:d=date.fromisoformat(request.args[key])
    except ValueError:abort(400)
    qs=[q.where(m.day>=d if key=='start' else m.day<=d) for q,m in zip(qs,models)]
  e,b,c=[db.session.scalars(q).all() for q in qs]; return analyze(e,b,{x.day for x in c})
 @app.get('/cruce')
 @protected
 def cruce():return render_template('cross.html',**result())
 @app.get('/cruce/exportar/<kind>')
 @protected
 def cross_export(kind):
  r=result(); out=io.StringIO();w=csv.writer(out,delimiter=';'); tables={'sin-censo':(['Fecha','RUT','Nombre','Empresa',*['Accesos '+s for s in ['DESAYUNO','ALMUERZO','CENA']]],r['details']),'empresas':(['Empresa','RUT únicos','Personas-día','Desayuno','Almuerzo','Cena'],r['companies']),'sin-consumo':(['Fecha','RUT','Empresa','Gerencia','CO MEL','AREA','Habitación'],[(x.day,x.rut,x.company,x.gerencia,x.co,x.area,x.room) for x in r['nofood']])}
  for f,items in r['groups'].items():tables[f]=([f,'Censo persona-día','Personas desayuno','Personas almuerzo','Personas cena','Accesos desayuno','Accesos almuerzo','Accesos cena','Con consumo','Sin consumo','Brecha desayuno','Brecha almuerzo','Brecha cena'],[(k,*a,*(a[0]-a[i] for i in (1,2,3))) for k,a in items])
  if kind not in tables:abort(404)
  h,rows=tables[kind];w.writerow(h)
  for row in rows:w.writerow(["'"+str(x) if str(x).startswith(('=','+','-','@','\t','\r')) else x for x in row])
  return Response('\ufeff'+out.getvalue(),mimetype='text/csv',headers={'Content-Disposition':f'attachment; filename={kind}.csv'})

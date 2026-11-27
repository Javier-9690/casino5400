from datetime import date
from collections import defaultdict
from sqlalchemy import select, func, UniqueConstraint, CheckConstraint, inspect, text
from sqlalchemy.exc import IntegrityError
from flask import request, render_template, redirect, url_for, flash, abort, session
import os, secrets

FIELDS = ('initial','rejected','ending','aramark','sales')
LABELS = ('Bandejas cargadas inicio','Bandejas rechazadas','Total bandejas','Bandejas término','Bandejas entregadas','Bandejas Aramark + subcontratos','Bandejas entregadas sin Aramark','Venta sin Aramark','Sin marca')

def calculate(initial,rejected,ending,aramark,sales):
    total=initial+rejected
    delivered=total-ending
    external=delivered-aramark
    return (initial,rejected,total,ending,delivered,aramark,external,sales,external-sales)

def install(app,db,protected,csrf,services):
    class Tray(db.Model):
        __tablename__='tray_control'
        id=db.Column(db.Integer,primary_key=True)
        day=db.Column(db.Date,nullable=False,index=True)
        service=db.Column(db.String(20),nullable=False)
        initial=db.Column(db.Integer,nullable=False)
        rejected=db.Column(db.Integer,nullable=False)
        ending=db.Column(db.Integer,nullable=False)
        aramark=db.Column(db.Integer,nullable=False)
        sales=db.Column(db.Integer,nullable=False)
        supervisor=db.Column(db.String(120),nullable=True)
        __table_args__=(UniqueConstraint('day','service',name='uq_tray_day_service'),CheckConstraint("service IN ('DESAYUNO','ALMUERZO','CENA')",name='ck_tray_service'),CheckConstraint('initial>=0 AND rejected>=0 AND ending>=0 AND aramark>=0 AND sales>=0 AND ending<=initial+rejected AND aramark<=initial+rejected-ending',name='ck_tray_counts'))
        @property
        def values(self):return calculate(*(getattr(self,k) for k in FIELDS))
    class Supervisor(db.Model):
        __tablename__='tray_supervisor'
        id=db.Column(db.Integer,primary_key=True)
        name=db.Column(db.String(120),nullable=False,unique=True)
        active=db.Column(db.Boolean,nullable=False,default=True)
    @app.post('/bandejas/supervisores')
    @protected
    def tray_supervisors():
        csrf()
        action=request.form.get('action')
        try:
            if action=='add':
                name=' '.join(request.form.get('name','').split()).upper()
                if not name or len(name)>120:raise ValueError('Ingresa un nombre válido (máximo 120 caracteres).')
                row=db.session.scalar(select(Supervisor).where(Supervisor.name==name))
                if row:row.active=True
                else:db.session.add(Supervisor(name=name,active=True))
                flash('Supervisor disponible en el formulario.')
            elif action=='remove':
                row=db.session.get(Supervisor,request.form.get('id',type=int))
                if row is None:raise ValueError('Supervisor no encontrado.')
                row.active=False
                flash('Supervisor retirado del listado. Se conserva el historial.')
            else:raise ValueError('Acción no válida.')
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            flash(str(e) if isinstance(e,ValueError) else 'No se pudo actualizar el listado.')
        return redirect(url_for('trays_page'))
    def query(args):
        q=select(Tray)
        for key in ('start','end'):
            if args.get(key):
                try:d=date.fromisoformat(args[key])
                except ValueError:abort(400)
                q=q.where(Tray.day>=d if key=='start' else Tray.day<=d)
        if args.get('service') in services:q=q.where(Tray.service==args['service'])
        return q
    @app.route('/bandejas',methods=['GET','POST'])
    @protected
    def trays_page():
        if request.method=='POST':
            csrf()
            try:
                day=date.fromisoformat(request.form['day']); service=request.form['service']
                vals=[int(request.form[k]) for k in FIELDS]
                if service not in services or any(v<0 or v>100000000 for v in vals):raise ValueError('Ingresa cantidades enteras no negativas y un servicio válido.')
                calc=calculate(*vals)
                if calc[4]<0 or calc[6]<0:raise ValueError('Las bandejas término no pueden superar el total, ni Aramark las entregadas.')
                edit=request.form.get('id')
                row=db.session.get(Tray,int(edit)) if edit else None
                if edit and row is None:raise ValueError('Registro no encontrado.')
                existing=db.session.scalar(select(Tray).where(Tray.day==day,Tray.service==service))
                if existing and (row is None or existing.id!=row.id):raise ValueError('Ya existe un registro para esa fecha y servicio. Utiliza Editar.')
                if row is None:row=Tray()
                supervisor=request.form.get('supervisor','')
                active=db.session.scalar(select(Supervisor).where(Supervisor.name==supervisor,Supervisor.active.is_(True)))
                if not supervisor or (active is None and supervisor!=row.supervisor):raise ValueError('Selecciona un supervisor disponible.')
                row.day=day;row.service=service;row.supervisor=supervisor
                for k,v in zip(FIELDS,vals):setattr(row,k,v)
                # Attach only after all mandatory fields have been set. A SELECT
                # on the supervisor otherwise triggers autoflush of an empty row.
                db.session.add(row)
                db.session.commit();flash('Control de bandejas guardado correctamente.')
                session['tray_entry_day']=day.isoformat()
                return redirect(url_for('trays_page'))
            except (ValueError,KeyError) as e:
                db.session.rollback();flash(str(e) or 'Revisa los campos.')
            except IntegrityError:
                db.session.rollback();app.logger.exception('Restricción de base de datos al guardar bandejas');flash('No se guardó el control: existe un duplicado o una restricción de datos. Revisa fecha, servicio y cantidades.')
            except Exception:
                db.session.rollback();app.logger.exception('Error guardando bandejas');flash('No se guardó el control por un error de base de datos. Consulta los logs de Render.')
        edit=request.args.get('edit',type=int)
        row=db.session.get(Tray,edit) if edit else None
        page=max(1,request.args.get('page',1,type=int))
        pag=db.paginate(query(request.args).order_by(Tray.day.desc(),Tray.service),page=page,per_page=50,error_out=False)
        return render_template('trays.html',rows=pag.items,pag=pag,edit=row,fields=FIELDS,labels=LABELS,supervisors=db.session.scalars(select(Supervisor).where(Supervisor.active.is_(True)).order_by(Supervisor.name)).all(),today=session.get('tray_entry_day',date.today().isoformat()),form=request.form if request.method=='POST' else None)
    @app.post('/bandejas/eliminar/<int:id>')
    @protected
    def trays_delete(id):
        csrf(); password=os.getenv('ADMIN_PASSWORD','')
        if not password or not secrets.compare_digest(password.encode(),request.form.get('password','').encode()):
            flash('Clave incorrecta. No se eliminó el registro.');return redirect(url_for('trays_page'))
        row=db.get_or_404(Tray,id);db.session.delete(row);db.session.commit();flash('Registro de bandejas eliminado.');return redirect(url_for('trays_page'))
    def summary(args):
        base=query(args).with_only_columns(Tray.day,Tray.service,*(getattr(Tray,k) for k in FIELDS)).subquery()
        cols=base.c
        rows=db.session.execute(select(cols.day,cols.service,*(func.sum(cols[k]) for k in FIELDS)).group_by(cols.day,cols.service)).all()
        daily=defaultdict(lambda:[0]*9); svc=defaultdict(lambda:[0]*9); total=[0]*9; pos=neg=0; poscount=negcount=0
        for day,service,*vals in rows:
            v=calculate(*vals)
            for bucket in (daily[str(day)],svc[service],total):
                for i,n in enumerate(v):bucket[i]+=n
            if v[8]>0:pos+=v[8];poscount+=1
            if v[8]<0:neg+=-v[8];negcount+=1
        dates=sorted(daily)
        def chart(title, mapping):return dict(title=title,labels=dates,unit='bandejas',series={label:[daily[d][i] for d in dates] for label,i in mapping})
        charts=[chart('Bandejas entregadas y venta sin Aramark',[('Entregadas sin Aramark',6),('Venta sin Aramark',7)]),chart('Evolución diaria · Sin marca (diferencia neta)',[('Sin marca',8)]),chart('Control físico diario',[('Total bandejas',2),('Entregadas',4),('Término',3)]),chart('Aramark y subcontratos · Bandejas entregadas',[('Aramark + subcontratos',5)]),chart('Bandejas rechazadas por día',[('Rechazadas',1)])]
        conclusions=[]
        if rows:
            rate=total[8]/total[6]*100 if total[6] else None
            conclusions.append(f'Se registraron {len(rows)} controles en {len(dates)} días, con {total[4]:,} bandejas entregadas y {total[5]:,} destinadas a Aramark y subcontratos.')
            conclusions.append(f'La diferencia neta entre bandejas entregadas sin Aramark y ventas fue {total[8]:,}.'+(f' Representa {rate:.2f}% de las bandejas entregadas sin Aramark.' if rate is not None else ' No existe denominador para calcular el porcentaje.'))
            conclusions.append(f'Existen {poscount} servicios con diferencia positiva (total {pos:,}) y {negcount} con diferencia negativa (total absoluto {neg:,}). Las diferencias opuestas no deben ocultarse mediante el saldo neto.')
            top=max(svc,key=lambda s:svc[s][4]);conclusions.append(f'{top.title()} presenta el mayor volumen físico acumulado: {svc[top][4]:,} bandejas entregadas.')
            if poscount:
                worst=max(rows,key=lambda r:calculate(*r[2:])[8]);conclusions.append(f'Mayor diferencia positiva individual: {worst[0]} · {worst[1].title()}, {calculate(*worst[2:])[8]:,} bandejas.')
            conclusions.append('Los controles son cantidades declaradas por servicio; una diferencia no demuestra por sí sola una venta omitida. Los días sin control no equivalen a cero.')
        return dict(total=total,labels=LABELS,services=[(s,svc[s]) for s in services if s in svc],charts=charts,conclusions=conclusions,count=len(rows),positive=pos,negative=neg,rate=total[8]/total[6]*100 if total[6] else None)
    return summary


def migrate_supervisors(db):
    # Preserve existing controls; seed once using a persistent marker table.
    with db.engine.begin() as conn:
        if conn.dialect.name=='postgresql':
            conn.execute(text('SELECT pg_advisory_xact_lock(540014)'))
        if 'supervisor' not in {c['name'] for c in inspect(conn).get_columns('tray_control')}:
            conn.execute(text('ALTER TABLE tray_control ADD COLUMN supervisor VARCHAR(120)'))
        conn.execute(text('CREATE TABLE IF NOT EXISTS tray_settings (key VARCHAR(80) PRIMARY KEY)'))
        seeded=conn.execute(text("SELECT key FROM tray_settings WHERE key='supervisors_seeded' ")).first()
        if not seeded:
            for name in ('M.SILVA-F.ROA','A.RODRIGUEZ-T.TRIGO'):
                conn.execute(text('INSERT INTO tray_supervisor (name, active) VALUES (:name, true) ON CONFLICT (name) DO NOTHING'),{'name':name})
            conn.execute(text("INSERT INTO tray_settings (key) VALUES ('supervisors_seeded')"))

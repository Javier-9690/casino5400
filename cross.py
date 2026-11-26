from collections import Counter, defaultdict
import re
from datetime import date, datetime
SERVICES=['DESAYUNO','ALMUERZO','CENA']
def rut(v):
 s=str(v or '').strip().upper(); s=re.sub(r'\.0$','',s); s=re.sub(r'[.\-\s]','',s)
 return s if re.fullmatch(r'[0-9]{6,8}[0-9K]',s) else ''
def day(v): return v.date() if isinstance(v,datetime) else v if isinstance(v,date) else date.fromisoformat(str(v).strip())
def analyze(entries,beds,covered):
 people=defaultdict(list); events=defaultdict(Counter); unmatched=defaultdict(list); unknown=[]; invalid=[]; matched=Counter(); total=Counter(); daily=defaultdict(Counter)
 for b in beds:
  if rut(b.rut):people[b.day,rut(b.rut)].append(b)
 for e in entries:
  total[e.service]+=1; daily[str(e.day)][e.service]+=1; r=rut(e.rut)
  if e.day not in covered: unknown.append(e);continue
  if not r:invalid.append(e);continue
  k=(e.day,r)
  if k in people:events[k][e.service]+=1;matched[e.service]+=1
  else: unmatched[k].append(e)
 groups={field:defaultdict(lambda: [0,0,0,0,0,0,0,0,0]) for field in ['gerencia','co','area']}; nofood=[]; conflicts=0
 for k,bs in people.items():
  counts=events[k]; conflicts+=int(len(bs)>1)
  if not counts:nofood.append(bs[0])
  for field,g in groups.items():
   vals={getattr(b,field) or 'Sin información' for b in bs}; label=next(iter(vals)) if len(vals)==1 else 'Conflicto de asignación'; a=g[label]; a[0]+=1
   for i,s in enumerate(SERVICES):a[1+i]+=int(counts[s]>0);a[4+i]+=counts[s]
   a[7]+=int(bool(counts));a[8]+=int(not counts)
 companies=defaultdict(lambda: [set(),0,Counter()]); details=[]
 for (d,r),es in unmatched.items():
  names={e.company or 'Sin empresa' for e in es}; label=next(iter(names)) if len(names)==1 else 'Conflicto de empresa'; a=companies[label];a[0].add(r);a[1]+=1;c=Counter(e.service for e in es);a[2].update(c);details.append((str(d),r,es[0].name,label,*[c[s] for s in SERVICES]))
 return dict(total=total,matched=matched,daily=sorted(daily.items()),groups={f:sorted(g.items()) for f,g in groups.items()}, companies=sorted([(k,len(v[0]),v[1],*[v[2][s] for s in SERVICES]) for k,v in companies.items()],key=lambda x:-x[2]),details=sorted(details),nofood=nofood,unknown=len(unknown),invalid=len(invalid),census=len(people),matched_people=sum(bool(v) for v in events.values()),unmatched_people=len(unmatched),unmatched_unique=len({r for d,r in unmatched}),conflicts=conflicts,unmatched_events=sum(len(es) for es in unmatched.values()))

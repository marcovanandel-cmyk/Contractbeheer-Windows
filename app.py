import os,sys,sqlite3,csv,shutil,tkinter as tk,math
from tkinter import ttk,messagebox,filedialog
from datetime import date,datetime,timedelta
from collections import defaultdict
from decimal import Decimal,ROUND_CEILING,ROUND_FLOOR
from overwerk_v16 import gross,migrate,dec
from perioden_v18 import setup as setup_periods, validate as validate_period, period_for, reassign
from veiligheid_v19 import validate_database, backup as safe_backup
BASE=os.path.dirname(os.path.abspath(sys.executable if getattr(sys,'frozen',False) else __file__));DB=os.path.join(BASE,'gegevens.db')
if not os.path.isfile(DB):
 import tkinter.messagebox as startup_messagebox
 temp=tk.Tk();temp.withdraw()
 startup_messagebox.showerror('Database ontbreekt','gegevens.db ontbreekt naast het programma.\nKopieer de volledige programmamap opnieuw of herstel een back-up.');temp.destroy();sys.exit(1)
try:
 con=sqlite3.connect(DB)
 if con.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('SQLite-integriteitscontrole mislukt')
 existing={r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
 if not {'uren','loon','instellingen'}.issubset(existing):raise ValueError('Verplichte tabellen ontbreken')
except Exception as exc:
 error=tk.Tk();error.withdraw();messagebox.showerror('Databasefout',str(exc));error.destroy();sys.exit(1)
con.execute('CREATE TABLE IF NOT EXISTS uren (datum TEXT PRIMARY KEY,type TEXT,start TEXT,einde TEXT,pauze REAL,uren REAL,overuren REAL,verlof REAL,opmerkingen TEXT,bron TEXT)')
con.execute('CREATE TABLE IF NOT EXISTS loon (jaar INTEGER,periode INTEGER,bruto REAL,netto REAL,ontvangen REAL,betaaldatum TEXT,opmerkingen TEXT,PRIMARY KEY(jaar,periode))')
con.execute('CREATE TABLE IF NOT EXISTS instellingen (sleutel TEXT PRIMARY KEY,waarde TEXT)')
con.execute('CREATE TABLE IF NOT EXISTS vakantiegeld (jaar INTEGER,datum TEXT,bruto REAL,netto REAL,ontvangen REAL,opmerking TEXT,PRIMARY KEY(jaar,datum))')
con.execute('CREATE TABLE IF NOT EXISTS mutaties (tijdstip TEXT,onderdeel TEXT,sleutel TEXT,actie TEXT,oude_waarde TEXT,nieuwe_waarde TEXT)')
con.execute('CREATE TABLE IF NOT EXISTS bronvergelijking (datum TEXT PRIMARY KEY,excel_uren REAL,excel_overuren REAL,berekend_uren REAL,berekend_verschil REAL,status TEXT)')
con.execute('CREATE TABLE IF NOT EXISTS tvt_boekingen (datum TEXT PRIMARY KEY,uren REAL,soort TEXT,opmerking TEXT)')
con.execute('CREATE TABLE IF NOT EXISTS overwerk_betalingen (datum TEXT PRIMARY KEY,uren REAL,uurloon REAL,toeslag_pct REAL,bruto REAL,status TEXT,betaaldatum TEXT,opmerking TEXT)')
migrate(con)
setup_periods(con)
con.commit()
def audit(onderdeel,sleutel,actie,old,new):
 con.execute('INSERT INTO mutaties VALUES(?,?,?,?,?,?)',(datetime.now().isoformat(timespec='seconds'),onderdeel,str(sleutel),actie,str(old),str(new)))
def setting(k,default):
 r=con.execute('SELECT waarde FROM instellingen WHERE sleutel=?',(k,)).fetchone();return r[0] if r else str(default)
def number(s):
 value=float(str(s).replace(',','.'))
 if not math.isfinite(value):raise ValueError('Voer een eindig getal in')
 return value
def time_minutes(s):
 a=s.split(':')
 if len(a)!=2:raise ValueError('Gebruik UU:MM')
 h,m=int(a[0]),int(a[1])
 if not (0<=h<24 and 0<=m<60):raise ValueError('Tijd buiten bereik')
 return h*60+m
def calc(start,end,pause):
 a=time_minutes(start);b=time_minutes(end);a=(a+14)//15*15;b=b//15*15
 if b<a:b+=1440
 p=number(pause)
 if p<0 or p>24:raise ValueError('Pauze moet tussen 0 en 24 uur liggen')
 v=(b-a)/60-p
 if v<0 or v>24:raise ValueError('Ongeldige werktijd of pauze')
 return round(v,3)
root=tk.Tk();root.title('Urenregistratie & Contractbeheer | versie 19');root.geometry('1200x790');root.minsize(900,620)
st=ttk.Style();st.theme_use('clam');st.configure('Treeview',rowheight=27);st.configure('TButton',padding=8)
side=tk.Frame(root,bg='#142a42',width=215);side.pack(side='left',fill='y');side.pack_propagate(False)
navcanvas=tk.Canvas(side,bg='#142a42',highlightthickness=0)
navscroll=ttk.Scrollbar(side,orient='vertical',command=navcanvas.yview)
navcanvas.configure(yscrollcommand=navscroll.set)
navscroll.pack(side='right',fill='y');navcanvas.pack(side='left',fill='both',expand=True)
navframe=tk.Frame(navcanvas,bg='#142a42');navwindow=navcanvas.create_window((0,0),window=navframe,anchor='nw')
navframe.bind('<Configure>',lambda e:navcanvas.configure(scrollregion=navcanvas.bbox('all')))
navcanvas.bind('<Configure>',lambda e:navcanvas.itemconfigure(navwindow,width=e.width))
navcanvas.bind('<MouseWheel>',lambda e:navcanvas.yview_scroll(-int(e.delta/120),'units'))
body=tk.Frame(root,bg='#f2f6fb');body.pack(side='left',fill='both',expand=True)
tk.Label(navframe,text='CONTRACTBEHEER\nVERSIE 19',font=('Segoe UI',14,'bold'),bg='#142a42',fg='white').pack(pady=25)
def page(title,subtitle=''):
 for child in body.winfo_children():child.destroy()
 tk.Label(body,text=title,font=('Segoe UI',23,'bold'),fg='#15324e',bg='#f2f6fb').pack(anchor='w',padx=24,pady=(20,4))
 tk.Label(body,text=subtitle,font=('Segoe UI',10),fg='#60758a',bg='#f2f6fb').pack(anchor='w',padx=24,pady=(0,12))
def cards(items):
 r=tk.Frame(body,bg='#f2f6fb');r.pack(fill='x',padx=18,pady=8)
 for label,value in items:
  f=tk.Frame(r,bg='white',highlightbackground='#dbe4ee',highlightthickness=1);f.pack(side='left',fill='both',expand=True,padx=5)
  tk.Label(f,text=label,bg='white',fg='#65758a').pack(anchor='w',padx=12,pady=(12,3))
  tk.Label(f,text=value,bg='white',fg='#087f92',font=('Segoe UI',18,'bold')).pack(anchor='w',padx=12,pady=(0,14))
def chart(title,points,color='#0e91ad'):
 tk.Label(body,text=title,bg='#f2f6fb',fg='#15324e',font=('Segoe UI',12,'bold')).pack(anchor='w',padx=24,pady=(8,2))
 canvas=tk.Canvas(body,height=150,bg='white',highlightthickness=0);canvas.pack(fill='x',padx=24,pady=3)
 def draw(e=None):
  canvas.delete('all');w=max(400,canvas.winfo_width());step=(w-35)/max(1,len(points));mx=max([abs(v) for _,v in points] or [1]) or 1
  for i,(name,value) in enumerate(points):
   x=16+i*step;h=96*abs(value)/mx
   canvas.create_rectangle(x,115-h,x+step*.68,115,fill=color if value>=0 else '#d97747',outline='')
   canvas.create_text(x+step*.34,134,text=str(name)[-7:],font=('Segoe UI',8),fill='#334155')
   canvas.create_text(x+step*.34,108-h,text=str(round(value,1)),font=('Segoe UI',8),fill='#334155')
 canvas.bind('<Configure>',draw)
def listing(cols,rows,callback=None):
 frame=tk.Frame(body);frame.pack(fill='both',expand=True,padx=24,pady=8)
 tree=ttk.Treeview(frame,columns=cols,show='headings');v=ttk.Scrollbar(frame,command=tree.yview);tree.configure(yscrollcommand=v.set)
 for col in cols:tree.heading(col,text=col);tree.column(col,width=110,anchor='center')
 for row in rows:tree.insert('','end',values=['' if x is None else x for x in row])
 tree.pack(side='left',fill='both',expand=True);v.pack(side='right',fill='y')
 if callback:tree.bind('<<TreeviewSelect>>',lambda e:callback(tree.item(tree.selection()[0],'values')) if tree.selection() else 'all')
 return tree
def form(fields,defaults,save):
 f=tk.Frame(body,bg='white',padx=12,pady=10);f.pack(fill='x',padx=24,pady=8);es=[]
 for i,(label,default) in enumerate(zip(fields,defaults)):
  r=i//4*2;c=i%4
  tk.Label(f,text=label,bg='white').grid(row=r,column=c,sticky='w',padx=5)
  e=ttk.Entry(f,width=22);e.insert(0,str(default));e.grid(row=r+1,column=c,padx=5,pady=(2,10));es.append(e)
 ttk.Button(f,text='Opslaan',command=lambda:save([e.get().strip() for e in es])).grid(row=((len(es)+3)//4)*2,column=0,sticky='w')
 return es
def filters(default_year=None):
 years=[r[0] for r in con.execute("SELECT DISTINCT CAST(substr(datum,1,4) AS INTEGER) FROM uren UNION SELECT DISTINCT jaar FROM loon ORDER BY 1 DESC")]
 years=[int(y) for y in years if y is not None]
 f=tk.Frame(body,bg='#f2f6fb');f.pack(anchor='w',padx=24,pady=5)
 tk.Label(f,text='Jaar:',bg='#f2f6fb').pack(side='left',padx=(0,8))
 choice=ttk.Combobox(f,values=['Alle jaren']+[str(y) for y in years],width=14,state='readonly')
 choice.set('Alle jaren' if default_year=='all' else str(default_year) if default_year in years else str(date.today().year) if date.today().year in years else 'Alle jaren')
 choice.pack(side='left');return choice

def validation_summary():
 today=date.today().isoformat()
 return {
  'lege_dagen':con.execute("SELECT COUNT(*) FROM uren WHERE type IS NULL OR TRIM(type)='' ").fetchone()[0],
  'toekomstige_dagen':con.execute('SELECT COUNT(*) FROM uren WHERE datum>?',(today,)).fetchone()[0],
  'toekomstige_loonregels':con.execute("SELECT COUNT(*) FROM loon WHERE betaaldatum>? AND betaaldatum<>''",(today,)).fetchone()[0],
  'loon_zonder_ontvangst':con.execute('SELECT COUNT(*) FROM loon WHERE COALESCE(ontvangen,0)=0').fetchone()[0],
  'dubieuze_tijden':con.execute("SELECT COUNT(*) FROM uren WHERE type='N' AND (start='' OR einde='')").fetchone()[0]
 }

def controle():
 page('Gegevenscontrole','Signalen uit de geïmporteerde Excelbron; lege en toekomstige regels zijn geen fouten op zichzelf.')
 result=validation_summary()
 cards([('Lege dagregels',str(result['lege_dagen'])),('Toekomstige dagen',str(result['toekomstige_dagen'])),('Toekomstige loonregels',str(result['toekomstige_loonregels']))])
 cards([('Loon zonder ontvangst',str(result['loon_zonder_ontvangst'])),('N-regels zonder tijden',str(result['dubieuze_tijden']))])
 tk.Label(body,text='Controleer de oorspronkelijke Excelbron voordat je ontbrekende waarden aanvult.\nEen bedrag 0 betekent niet automatisch dat er niet betaald is.\nHistorische en toekomstige records worden niet automatisch verwijderd.',bg='#f2f6fb',justify='left',fg='#975a16').pack(anchor='w',padx=24,pady=15)
 listing(['Datum','Type','Begin','Einde','Uren','Bron'],con.execute("SELECT datum,type,start,einde,ROUND(uren,2),bron FROM uren WHERE type='' OR datum>? OR (type='N' AND (start='' OR einde='')) ORDER BY datum DESC LIMIT 400",(date.today().isoformat(),)).fetchall())

def vergelijking():
 page('Excel-formulecontrole','Vergelijk de originele Excel-celwaarden met opnieuw berekende kwartieruren. Verschillen worden niet automatisch gecorrigeerd.')
 rows=con.execute("SELECT datum,ROUND(excel_uren,3),ROUND(berekend_uren,3),ROUND(berekend_verschil,3),ROUND(excel_overuren,3),status FROM bronvergelijking ORDER BY datum DESC").fetchall()
 ok=sum(1 for r in rows if r[5]=='Gelijk');diff=sum(1 for r in rows if r[5]=='Verschil');unknown=len(rows)-ok-diff
 cards([('Gelijk',str(ok)),('Verschil',str(diff)),('Niet te toetsen',str(unknown))])
 tk.Label(body,text='Excel-formule: CEILING(start, 15 minuten), FLOOR(einde, 15 minuten), minus pauze.\nDe Excel-kolom voor overuren gebruikt aanvullende regels; deze worden nog niet volledig nagebouwd.',bg='#f2f6fb',justify='left',fg='#975a16').pack(anchor='w',padx=24,pady=6)
 listing(['Datum','Excel-uren','Herberekend','Verschil','Excel-overuren','Status'],rows)

def contractinfo():
 page('Contract en cao','44 uur regulier betaald; overuren worden uitbetaald en niet naar TVT omgezet.')
 cards([('Betaalde contracturen/week',setting('contracturen','44')+' u'),('Roosteruren/dag',setting('daguren','8.8')+' u'),('Basisuurloon',f"€ {number(setting('uurloon','22.264')):.3f}"),('Cao-referentie',setting('cao_norm_week','38')+' u/week')])
 tk.Label(body,text='Cao: Metaal en Techniek (Kleinmetaal), Metaalbewerkingsbedrijf.\nAfspraak: 44 uur per week worden regulier betaald, NIET automatisch 6 overuren.\nHet cao-gemiddelde van 38 uur/week is alleen een referentie; controleer rooster, ATV en afspraken.\nOveruren worden uitbetaald, niet naar TVT omgezet. Toeslagpercentage alleen na controle handmatig invoeren.',bg='#f2f6fb',fg='#7c4a13',justify='left',wraplength=760).pack(anchor='w',padx=24,pady=15)

def loonperioden():
 page('Loonperioden Balvert','Voer de werkelijke begin- en einddatums uit het loonrooster in. Geen automatische jaarovergang.')
 tk.Label(body,text='Een 53e week of afwijkend loonjaar kan worden vastgelegd met eigen datums.\nZonder vastgelegde periode blijven overwerkregels Niet ingedeeld.',bg='#f2f6fb',fg='#975a16',justify='left').pack(anchor='w',padx=24,pady=6)
 def save(v):
  try:
   year,num,start,end=v;year,num,start,end=validate_period(con,year,num,start,end)
   con.execute('INSERT OR REPLACE INTO loonperiode_kalender VALUES(?,?,?,?)',(year,num,start,end))
   audit('loonperioden',f'{year}-{num}','opgeslagen','',v)
   con.commit();reassign(con);loonperioden()
  except Exception as ex:messagebox.showerror('Loonperiode ongeldig',str(ex))
 es=form(['Loonjaar','Periode 1-14','Begindatum JJJJ-MM-DD','Einddatum JJJJ-MM-DD'],[date.today().year,1,'',''],save)
 def selected(row):
  for e,x in zip(es,row):e.delete(0,'end');e.insert(0,str(x))
 def remove():
  try:
   year=int(es[0].get());num=int(es[1].get())
   if not messagebox.askyesno('Periode verwijderen',f'{year} periode {num} verwijderen? Overwerkregels worden opnieuw ingedeeld.'):return
   con.execute('DELETE FROM loonperiode_kalender WHERE jaar=? AND periode=?',(year,num))
   audit('loonperioden',f'{year}-{num}','verwijderd','','');con.commit();reassign(con);loonperioden()
  except Exception as ex:messagebox.showerror('Fout',str(ex))
 ttk.Button(body,text='Geselecteerde loonperiode verwijderen',command=remove).pack(anchor='w',padx=24,pady=4)
 listing(['Loonjaar','Periode','Begin','Einde'],con.execute('SELECT * FROM loonperiode_kalender ORDER BY startdatum DESC').fetchall(),selected)

def overwerkbetaling():
 page('Overuren uitbetalen','Meerdere regels per dag, centafronding en indeling via expliciete loonperioden.')
 tk.Label(body,text='Overuren worden uitbetaald. Vul alleen bevestigde uren en een gecontroleerde toeslag in.\nLoonperiode-indeling vereist vastgelegde start- en einddatums uit het loonrooster.',bg='#f2f6fb',fg='#975a16',justify='left').pack(anchor='w',padx=24)
 ttk.Button(body,text='Loonperioden instellen / controleren',command=loonperioden).pack(anchor='w',padx=24,pady=6)
 selected_id=tk.StringVar(value='')
 def save(v):
  try:
   d,h,rate,pct,status,paid,note=v;date.fromisoformat(d)
   amount=gross(h,rate,pct)
   if status not in ('Goedgekeurd','Uitbetaald'):raise ValueError('Kies Goedgekeurd of Uitbetaald')
   if status=='Uitbetaald':date.fromisoformat(paid)
   elif paid:raise ValueError('Betaaldatum uitsluitend bij Uitbetaald')
   period=period_for(con,d)
   rid=selected_id.get()
   old=con.execute('SELECT * FROM overwerk_regels WHERE id=?',(rid,)).fetchone() if rid else None
   if old and not messagebox.askyesno('Wijzigen','Geselecteerde overwerkregel wijzigen?'):return
   if not old:
    duplicates=con.execute('SELECT COUNT(*) FROM overwerk_regels WHERE datum=? AND uren=? AND toeslag_pct=? AND status=?',(d,str(dec(h)),str(dec(pct)),status)).fetchone()[0]
    if duplicates and not messagebox.askyesno('Mogelijk dubbel','Er bestaat al een regel met dezelfde datum, uren, toeslag en status. Toch toevoegen?'):return
   if old:
    con.execute("UPDATE overwerk_regels SET datum=?,uren=?,uurloon=?,toeslag_pct=?,bruto=?,status=?,betaaldatum=?,periode_jaar=?,periode=?,opmerking=? WHERE id=?",
      (d,str(dec(h)),str(dec(rate)),str(dec(pct)),str(amount),status,paid,period[0] if period else None,period[1] if period else None,note,int(rid)))
   else:
    con.execute("INSERT INTO overwerk_regels (datum,uren,uurloon,toeslag_pct,bruto,status,betaaldatum,periode_jaar,periode,opmerking) VALUES(?,?,?,?,?,?,?,?,?,?)",
      (d,str(dec(h)),str(dec(rate)),str(dec(pct)),str(amount),status,paid,period[0] if period else None,period[1] if period else None,note))
   audit('overwerk',rid or d,'wijziging' if old else 'nieuw',old,v);con.commit();overwerkbetaling()
  except Exception as ex:messagebox.showerror('Invoerfout',str(ex))
 es=form(['Datum JJJJ-MM-DD','Bevestigde uren','Uurloon €','Toeslag %','Status Goedgekeurd/Uitbetaald','Betaaldatum','Opmerking'],
   [date.today().isoformat(),'1',setting('uurloon','22.264'),'0','Goedgekeurd','',''],save)
 def delete_selected():
  rid=selected_id.get()
  if not rid:messagebox.showwarning('Selecteer','Selecteer eerst een overwerkregel.');return
  old=con.execute('SELECT * FROM overwerk_regels WHERE id=?',(rid,)).fetchone()
  if not old:return
  if not messagebox.askyesno('Verwijderen',f'Overwerkregel {rid} definitief verwijderen?'):return
  audit('overwerk',rid,'verwijderd',old,'')
  con.execute('DELETE FROM overwerk_regels WHERE id=?',(rid,));con.commit();overwerkbetaling()
 ttk.Button(body,text='Geselecteerde overwerkregel verwijderen',command=delete_selected).pack(anchor='w',padx=24,pady=3)
 def new():
  selected_id.set('')
  for e,val in zip(es,[date.today().isoformat(),'1',setting('uurloon','22.264'),'0','Goedgekeurd','','']):
   e.delete(0,'end');e.insert(0,val)
 ttk.Button(body,text='Nieuwe regel (ook op dezelfde datum)',command=new).pack(anchor='w',padx=24,pady=3)
 rows=con.execute("""SELECT id,datum,uren,uurloon,toeslag_pct,bruto,status,COALESCE(betaaldatum,''),
    CASE WHEN periode IS NULL THEN 'Niet ingedeeld' ELSE CAST(periode_jaar AS TEXT)||'-P'||printf('%02d',periode) END,
    COALESCE(opmerking,'') FROM overwerk_regels ORDER BY datum DESC,id DESC""").fetchall()
 approved=sum((dec(r[5]) for r in rows if r[6]=='Goedgekeurd'),Decimal('0'))
 paid_total=sum((dec(r[5]) for r in rows if r[6]=='Uitbetaald'),Decimal('0'))
 cards([('Nog uit te betalen (bruto)',f'€ {approved:.2f}'),('Geregistreerd uitbetaald',f'€ {paid_total:.2f}'),('Niet ingedeeld',str(sum(r[8]=='Niet ingedeeld' for r in rows)))])
 def select(row):
  selected_id.set(row[0])
  for e,x in zip(es,[row[1],row[2],row[3],row[4],row[6],row[7],row[9]]):e.delete(0,'end');e.insert(0,str(x))
 listing(['ID','Datum','Uren','Uurloon','Toeslag %','Bruto €','Status','Betaaldatum','Periode','Opmerking'],rows,select)
 tk.Label(body,text='Bruto = uren × uurloon × (1 + toeslag/100), afgerond met Decimal ROUND_HALF_UP.\nLoonperioden worden uitsluitend toegekend wanneer de datum binnen een vastgelegde periode valt.\nStatus Uitbetaald is een registratie, geen automatische bank- of loonstrookcontrole.',bg='#f2f6fb',fg='#975a16',justify='left').pack(anchor='w',padx=24,pady=4)

def overwerkcontrole():
 page('Controle overwerkbetalingen','Controleer of goedgekeurde overuren zijn verwerkt, zonder bedragen dubbel bij het reguliere loon op te tellen.')
 rows=con.execute("SELECT id,datum,uren,bruto,status,COALESCE(betaaldatum,''),COALESCE(periode_jaar,''),COALESCE(periode,''),COALESCE(opmerking,'') FROM overwerk_regels ORDER BY datum DESC,id DESC").fetchall()
 outstanding=sum((dec(r[3]) for r in rows if r[4]=='Goedgekeurd'),Decimal('0'))
 paid=sum((dec(r[3]) for r in rows if r[4]=='Uitbetaald'),Decimal('0'))
 missing=sum(1 for r in rows if r[6]=='' or r[7]=='')
 cards([('Nog goedgekeurd',f'€ {outstanding:.2f}'),('Als uitbetaald geregistreerd',f'€ {paid:.2f}'),('Geen periode',str(missing))])
 byperiod={}
 for r in rows:
  key=f'{r[6]}-P{int(r[7]):02d}' if r[6]!='' and r[7]!='' else 'Niet ingedeeld'
  if key not in byperiod:byperiod[key]=[Decimal('0'),Decimal('0'),0]
  byperiod[key][0 if r[4]=='Goedgekeurd' else 1]+=dec(r[3]);byperiod[key][2]+=1
 listing(['Periode','Nog goedgekeurd €','Geregistreerd betaald €','Aantal regels'],[(k,str(v[0]),str(v[1]),v[2]) for k,v in sorted(byperiod.items(),reverse=True)])
 tk.Label(body,text='Deze bedragen zijn geen bewijs van bankbetaling. Vergelijk met loonstroken en bankafschriften.\nDe gewone loonadministratie kan deze overwerkbedragen al bevatten.',bg='#f2f6fb',fg='#975a16',justify='left').pack(anchor='w',padx=24,pady=8)

def tvt_register():
 page('TVT-register','Apart tijd-voor-tijdregister. Positieve uren zijn opgebouwd, negatieve opgenomen; geen automatische cao-aanspraak.')
 def save(v):
  try:
   d,h,kind,note=v;date.fromisoformat(d);amount=number(h)
   if amount<=0 or amount>24:raise ValueError('Voer een aantal uren groter dan 0 en maximaal 24 in')
   if kind.lower() not in ('opbouw','opname'):raise ValueError('Soort moet Opbouw of Opname zijn')
   if con.execute('SELECT 1 FROM tvt_boekingen WHERE datum=?',(d,)).fetchone() and not messagebox.askyesno('Bestaande boeking','Boeking op deze datum vervangen?'):return
   signed=amount if kind.lower()=='opbouw' else -amount
   old=con.execute('SELECT * FROM tvt_boekingen WHERE datum=?',(d,)).fetchone()
   audit('TVT',d,'wijziging' if old else 'nieuw',old,v)
   con.execute('INSERT OR REPLACE INTO tvt_boekingen VALUES(?,?,?,?)',(d,signed,kind.title(),note));con.commit();tvt_register()
  except Exception as ex:messagebox.showerror('Invoerfout',str(ex))
 es=form(['Datum JJJJ-MM-DD','Uren (positief)','Soort: Opbouw of Opname','Opmerking'],[date.today().isoformat(),'1','Opbouw',''],save)
 rows=con.execute('SELECT datum,ROUND(uren,2),soort,opmerking FROM tvt_boekingen ORDER BY datum DESC').fetchall()
 cards([('Opgebouwd',f"{con.execute('SELECT COALESCE(SUM(uren),0) FROM tvt_boekingen WHERE uren>0').fetchone()[0]:.2f} u"),('Opgenomen',f"{-con.execute('SELECT COALESCE(SUM(uren),0) FROM tvt_boekingen WHERE uren<0').fetchone()[0]:.2f} u"),('Saldo',f"{con.execute('SELECT COALESCE(SUM(uren),0) FROM tvt_boekingen').fetchone()[0]:.2f} u")])
 def select(row):
  for e,x in zip(es,[row[0],abs(number(row[1])),'Opbouw' if number(row[1])>=0 else 'Opname',row[3]]):e.delete(0,'end');e.insert(0,str(x))
 listing(['Datum','Mutatie uren','Soort','Opmerking'],rows,select)

def loonindicatie():
 page('Contractloon indicatie','Rekenhulp op basis van 44 reguliere betaalde uren en het vastgelegde uurloon; geen salarisstrook.')
 week=number(setting('contracturen','44'));hour=number(setting('uurloon','22.264'))
 cards([('Uurloon',f'€ {hour:.3f}'),('Bruto weekbasis',f'€ {week*hour:,.2f}'),('Bruto 4 weken',f'€ {4*week*hour:,.2f}'),('Bruto jaarbasis (52 weken)',f'€ {52*week*hour:,.2f}')])
 tk.Label(body,text='Indicatie exclusief vakantiegeld, eventuele toeslagen, ziekte, loonverhogingen, belastingen en pensioen.\nDe cao-norm van 38 uur is niet gebruikt om automatisch 6 overuren te berekenen.\nControleer je daadwerkelijke bruto periodieke loon met de loonstrook.',bg='#f2f6fb',fg='#975a16',justify='left',wraplength=770).pack(anchor='w',padx=24,pady=14)

def dashboard():
 page('Dashboard contract','Balvert Betonstaal | 44 uur per week regulier betaald | Cao Metaal en Techniek')
 today=date.today().isoformat()
 total=con.execute("SELECT COUNT(*),COALESCE(SUM(uren),0),COALESCE(SUM(overuren),0),COALESCE(SUM(verlof),0) FROM uren WHERE datum<=? AND type<>''",(today,)).fetchone()
 future=con.execute("SELECT COUNT(*) FROM uren WHERE datum>? OR type=''",(today,)).fetchone()[0]
 paid=con.execute("SELECT COALESCE(SUM(ontvangen),0) FROM loon WHERE betaaldatum<=? AND betaaldatum<>''",(today,)).fetchone()[0]
 holiday=con.execute('SELECT COALESCE(SUM(ontvangen),0) FROM vakantiegeld WHERE datum<=?',(today,)).fetchone()[0]
 cards([('Geregistreerde dagen',str(total[0])),('Uren t/m vandaag',f'{total[1]:.1f} u'),('Overuren bron',f'{total[2]:.1f} u'),('Ontvangen loon',f'€ {paid:,.2f}')])
 cards([('Toekomstig / leeg',str(future)),('Verlof opgenomen',f'{total[3]:.2f} u'),('Vakantiegeld ontvangen',f'€ {holiday:,.2f}'),('Regulier betaald/week',setting('contracturen','44')+' u')])
 m=con.execute("SELECT substr(datum,1,7),SUM(uren) FROM uren WHERE type='N' AND datum<=? GROUP BY 1 ORDER BY 1 DESC LIMIT 12",(today,)).fetchall()[::-1]
 chart('Gewerkte uren per maand t/m vandaag',m)
 p=con.execute("SELECT jaar,periode,ontvangen FROM loon WHERE ontvangen>0 AND betaaldatum<>'' AND betaaldatum<=? ORDER BY jaar DESC,periode DESC LIMIT 12",(today,)).fetchall()[::-1]
 chart('Ontvangen loon (alleen met betaaldatum)',[(f'{y}-{period:02}',v) for y,period,v in p],'#16a34a')
def uren():
 page('Urenregistratie','Geïmporteerde Excel-waarden blijven bewaard; nieuwe invoer rondt kwartieren af.')
 def save(v):
  try:
   d,t,start,end,pause,leave,note=v;date.fromisoformat(d);h=calc(start,end,pause) if t.upper() in ('N','TVT','OV') else 0.0;leave=number(leave)
   if leave<0 or leave>24:raise ValueError('Verlof moet tussen 0 en 24 uur liggen')
   if t.upper() not in ('N','V','Z','FD','TVT','OV'):raise ValueError('Onbekend type')
   over=0.0 # Geen automatische overuren: contract 44u betaald; toetsing per rooster/week vereist
   
   if con.execute('SELECT 1 FROM uren WHERE datum=?',(d,)).fetchone() and not messagebox.askyesno('Bestaande dag','Deze datum bestaat al. Overschrijven?'):return
   previous=con.execute('SELECT * FROM uren WHERE datum=?',(d,)).fetchone()
   if previous and previous[-1]=='Excel' and not messagebox.askyesno('Excel-bronwaarde','Je vervangt een oorspronkelijke Excel-registratie. De bron blijft in de Excelbijlage, maar de databasewaarde wordt overschreven. Doorgaan?'):return
   audit('uren',d,'wijziging' if previous else 'nieuw',previous,v)
   con.execute('INSERT OR REPLACE INTO uren VALUES(?,?,?,?,?,?,?,?,?,?)',(d,t.upper(),start,end,number(pause),h,round(over,3),leave,note,'handmatig v19'));con.commit();uren()
  except Exception as ex:messagebox.showerror('Invoerfout',str(ex))
 es=form(['Datum JJJJ-MM-DD','Type (N/V/Z/FD/TvT/OV)','Begin UU:MM','Einde UU:MM','Pauze uren','Verlofuren','Opmerking'],[date.today().isoformat(),'N','07:00','16:00','0,5','0',''],save)
 def select(row):
  for e,x in zip(es,[row[0],row[1],row[2],row[3],row[4],row[7],row[8]]):e.delete(0,'end');e.insert(0,x)
 def remove():
  d=es[0].get()
  if messagebox.askyesno('Verwijderen',f'Datum {d} verwijderen?'):
   old=con.execute('SELECT * FROM uren WHERE datum=?',(d,)).fetchone();audit('uren',d,'verwijderd',old,'');con.execute('DELETE FROM uren WHERE datum=?',(d,));con.commit();uren()
 ttk.Button(body,text='Verwijder geselecteerde datum',command=remove).pack(anchor='w',padx=24)
 rows=con.execute('SELECT datum,type,start,einde,pauze,ROUND(uren,2),ROUND(overuren,2),ROUND(verlof,2),opmerkingen,bron FROM uren ORDER BY datum DESC').fetchall()
 listing(['Datum','Type','Begin','Einde','Pauze','Uren','Overuren','Verlof','Opmerking','Bron'],rows,select)
def overuren(year=None):
 page('Overurenoverzicht','Historische Excel-dagverschillen blijven zichtbaar; wekelijkse overschrijding 44 uur is slechts een controlesignaal.')
 sums=defaultdict(lambda:[0,0])
 for d,t,h,o in con.execute('SELECT datum,type,uren,overuren FROM uren'):
  x=date.fromisoformat(d).isocalendar()
  if t=='N':sums[(x.year,x.week)][0]+=h or 0
  sums[(x.year,x.week)][1]+=o or 0
 rows=[(y,w,round(v[0],2),round(v[1],2)) for (y,w),v in sorted(sums.items(),reverse=True)]
 selector=filters(year)
 selected=selector.get();rows=[r for r in rows if selected=='Alle jaren' or str(r[0])==selected]
 cards([('Weken met registraties',str(len(rows))),('Excel-dagverschil som',f'{sum(r[3] for r in rows):.2f} u'),('Gewerkte uren > 44u (signaal)',f'{sum(max(0,r[2]-number(setting("contracturen","44"))) for r in rows):.2f} u')])
 chart('Excel-dagverschil laatste 12 weken',[(f'{y}-W{w:02}',o) for y,w,h,o in rows[:12][::-1]])
 listing(['Jaar','Week','Gewerkte uren','Excel-dagverschil'],rows)
 selector.bind('<<ComboboxSelected>>',lambda e:overuren(int(selector.get()) if selector.get().isdigit() else 'all'))
def leave_accrual():
 try:
  start=date.fromisoformat(setting('contract_start','2026-05-18'))
  end=date.today();annual=number(setting('verlof_opbouw_jaar','0'))
  return max(0,(end-start).days+1)/365.2425*annual if end>=start else 0
 except (ValueError,TypeError):return 0

def verlof():
 page('Verlofregistratie','Historische verlofuren uit Excel en nieuw geboekte verlofuren.')
 rows=con.execute('SELECT datum,type,verlof,opmerkingen FROM uren WHERE verlof>0 ORDER BY datum DESC').fetchall()
 used=sum(float(r[2]) for r in rows if r[0]<=date.today().isoformat());planned=sum(float(r[2]) for r in rows if r[0]>date.today().isoformat());start=number(setting('verlof_start','145.725'))
 accrued=leave_accrual()
 cards([('Excel beginsaldo',f'{start:.2f} u'),('Opbouw sinds contractstart',f'{accrued:.2f} u'),('Opgenomen t/m vandaag',f'{used:.2f} u'),('Indicatief saldo',f'{start+accrued-used:.2f} u')])
 tk.Label(body,text=f'Gepland verlof na vandaag: {planned:.2f} uur',bg='#f2f6fb',fg='#334155').pack(anchor='w',padx=24)
 tk.Label(body,text='Opbouw staat standaard UIT (0 uur/jaar). Stel een overeengekomen jaartarief in bij Instellingen.\nLet op: beginsaldo kan al opgebouwde uren bevatten; voorkom dubbeltelling.',bg='#f2f6fb',fg='#a16207',justify='left').pack(anchor='w',padx=24)
 tk.Label(body,text='Verlof wijzigen: open Urenregistratie en selecteer de betreffende datum.',bg='#f2f6fb').pack(anchor='w',padx=24)
 listing(['Datum','Type','Verlofuren','Opmerking'],rows)
def loon(year=None):
 page('Loonbetalingen','Vierwekelijkse perioden, ontvangen bedragen en verschil ten opzichte van netto.')
 def save(v):
  try:
   y,p,b,n,o,d,note=v;y=int(y);p=int(p)
   if not 1<=p<=13:raise ValueError('Periode moet 1 t/m 13 zijn')
   if d:date.fromisoformat(d)
   
   if con.execute('SELECT 1 FROM loon WHERE jaar=? AND periode=?',(y,p)).fetchone() and not messagebox.askyesno('Bestaande periode','Deze loonperiode bestaat al. Overschrijven?'):return
   previous=con.execute('SELECT * FROM loon WHERE jaar=? AND periode=?',(y,p)).fetchone()
   audit('loon',f'{y}-{p}','wijziging' if previous else 'nieuw',previous,v)
   con.execute('INSERT OR REPLACE INTO loon VALUES(?,?,?,?,?,?,?)',(y,p,number(b),number(n),number(o),d,note));con.commit();loon()
  except Exception as ex:messagebox.showerror('Invoerfout',str(ex))
 es=form(['Jaar','Periode 1-13','Bruto €','Netto €','Ontvangen €','Betaaldatum','Opmerking'],[date.today().year,1,0,0,0,'',''],save)
 def select(row):
  for e,x in zip(es,[row[0],row[1],row[2],row[3],row[4],row[6],row[7]]):e.delete(0,'end');e.insert(0,x)
 rows=[(y,p,round(b or 0,2),round(n or 0,2),round(o or 0,2),round((o or 0)-(n or 0),2),d,note) for y,p,b,n,o,d,note in con.execute('SELECT * FROM loon ORDER BY jaar DESC,periode DESC')]
 selector=filters(year);rows=[r for r in rows if selector.get()=='Alle jaren' or str(r[0])==selector.get()]
 period_frame=tk.Frame(body,bg='#f2f6fb');period_frame.pack(anchor='w',padx=24)
 tk.Label(period_frame,text='Periode:',bg='#f2f6fb').pack(side='left')
 period_choice=ttk.Combobox(period_frame,values=['Alle perioden']+[str(i) for i in range(1,14)],state='readonly',width=15)
 period_choice.set('Alle perioden');period_choice.pack(side='left',padx=8)
 chart('Ontvangen loon (laatste 12 perioden met betaling)',[(f'{r[0]}-{r[1]:02}',r[4]) for r in rows if r[4]>0][:12][::-1],'#16a34a')
 table=listing(['Jaar','Periode','Bruto','Netto','Ontvangen','Verschil','Betaaldatum','Opmerking'],rows,select)
 def filter_period(event=None):
  selected=period_choice.get();table.delete(*table.get_children())
  for row in rows:
   if selected=='Alle perioden' or str(row[1])==selected:table.insert('','end',values=row)
 period_choice.bind('<<ComboboxSelected>>',filter_period)
 selector.bind('<<ComboboxSelected>>',lambda e:loon(int(selector.get()) if selector.get().isdigit() else 'all'))
def holidaypay():
 page('Vakantiegeld','Registreer de uitbetaling afzonderlijk van de gewone vierwekelijkse loonbetalingen.')
 def save(v):
  try:
   year,d,b,n,o,note=v;year=int(year);date.fromisoformat(d)
   previous=con.execute('SELECT * FROM vakantiegeld WHERE jaar=? AND datum=?',(year,d)).fetchone()
   if previous and not messagebox.askyesno('Bestaande uitbetaling','Deze uitbetaling bestaat al. Overschrijven?'):return
   audit('vakantiegeld',d,'wijziging' if previous else 'nieuw',previous,v)
   con.execute('INSERT OR REPLACE INTO vakantiegeld VALUES(?,?,?,?,?,?)',(year,d,number(b),number(n),number(o),note));con.commit();holidaypay()
  except Exception as ex:messagebox.showerror('Invoerfout',str(ex))
 es=form(['Jaar','Betaaldatum JJJJ-MM-DD','Bruto €','Netto €','Ontvangen €','Opmerking'],[date.today().year,date.today().isoformat(),'0','0','0',''],save)
 def select(row):
  for e,x in zip(es,row):e.delete(0,'end');e.insert(0,x)
 rows=con.execute('SELECT jaar,datum,bruto,netto,ontvangen,opmerking FROM vakantiegeld ORDER BY jaar DESC,datum DESC').fetchall()
 cards([('Totaal ontvangen',f'€ {sum((r[4] or 0) for r in rows):,.2f}'),('Uitbetalingen',str(len(rows)))])
 listing(['Jaar','Betaaldatum','Bruto','Netto','Ontvangen','Opmerking'],rows,select)
def history():
 page('Wijzigingsgeschiedenis','Nieuwe wijzigingen vanaf versie 19 worden vastgelegd. Historische wijzigingen uit oudere versies zijn niet beschikbaar.')
 rows=con.execute('SELECT tijdstip,onderdeel,sleutel,actie,substr(oude_waarde,1,110),substr(nieuwe_waarde,1,110) FROM mutaties ORDER BY rowid DESC LIMIT 1000').fetchall()
 listing(['Tijdstip','Onderdeel','Sleutel','Actie','Oude waarde','Nieuwe waarde'],rows)
def migratie():
 page('Gegevens uit vorige versie overzetten','Selecteer een eerdere gegevens.db; controleer zorgvuldig welke regels worden overgenomen.')
 tk.Label(body,text='Maak eerst een back-up. De huidige Excel-bronvergelijking blijft behouden.\nDe bron-database wordt uitsluitend gelezen. Bij eenzelfde sleutel wint een handmatig gewijzigde regel uit de oude versie.',bg='#f2f6fb',fg='#975a16',justify='left').pack(anchor='w',padx=24,pady=8)
 import_loon=tk.BooleanVar(value=False)
 ttk.Checkbutton(body,text='Ook ALLE loonperioden uit oude versie overnemen (overschrijft dezelfde perioden)',variable=import_loon).pack(anchor='w',padx=24,pady=6)
 def run():
  source=filedialog.askopenfilename(title='Selecteer oude gegevens.db',filetypes=[('SQLite database','*.db'),('Alle bestanden','*.*')])
  if not source:return
  if os.path.abspath(source)==os.path.abspath(DB):messagebox.showerror('Fout','Kies de database uit een andere programmamap.');return
  old=None
  try:
   old=sqlite3.connect('file:'+source.replace('?', '%3F')+'?mode=ro',uri=True)
   if old.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('Bron-database is beschadigd')
   tables={r[0] for r in old.execute("SELECT name FROM sqlite_master WHERE type='table'")}
   if not {'uren','loon','instellingen'}.issubset(tables):raise ValueError('Geen geldige Contractbeheer-database')
   available=[t for t in ('uren','loon','vakantiegeld','instellingen','mutaties') if t in tables]
   planned={};counts={}
   for t in available:
    columns=[r[1] for r in con.execute('PRAGMA table_info('+t+')')]
    oldcols=[r[1] for r in old.execute('PRAGMA table_info('+t+')')]
    if columns!=oldcols:raise ValueError('Kolomindeling verschilt voor '+t)
    rows=old.execute('SELECT * FROM '+t).fetchall();counts[t]=len(rows)
    if t=='uren':rows=[r for r in rows if r[-1]!='Excel']
    elif t=='loon':
     # Only manually altered or newly added periods: source does not mark these.
     # Preserve current values unless user explicitly elects to copy all loonperioden.
     if not import_loon.get():rows=[]
    elif t=='instellingen':rows=[r for r in rows if r[0] not in ('contract_start','contracturen','daguren','uurloon','cao_norm_week','cao','betaling_44u','verlof_start','overuren_bestemming')]
    planned[t]=rows
   msg='Bron bevat: '+', '.join(f'{t}: {n}' for t,n in counts.items())+'\n\nTe importeren: '+', '.join(f'{t}: {len(v)}' for t,v in planned.items())+'\n\nLoonperioden worden alleen overgenomen als de optie is aangevinkt. Doorgaan?'
   if not messagebox.askyesno('Import controleren',msg):return
   # Atomic local backup before transaction
   backup_path=os.path.join(BASE,'backup_voor_import_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.db')
   safe_backup(con,backup_path)
   with con:
    for t,rows in planned.items():
     if t=='mutaties':
      for r in rows:con.execute('INSERT INTO mutaties VALUES('+','.join('?'*len(r))+')',r)
     else:
      for r in rows:con.execute('INSERT OR REPLACE INTO '+t+' VALUES('+','.join('?'*len(r))+')',r)
    # Overwerkregels uit V15 (een regel per datum) of V16 (meerdere regels) overnemen.
    if 'overwerk_regels' in tables:
     for r in old.execute('SELECT datum,uren,uurloon,toeslag_pct,bruto,status,betaaldatum,periode_jaar,periode,opmerking,bron FROM overwerk_regels'):
      if not con.execute("SELECT 1 FROM overwerk_regels WHERE datum=? AND uren=? AND bruto=? AND status=? AND COALESCE(opmerking,'')=COALESCE(?,'')",(r[0],r[1],r[4],r[5],r[9])).fetchone():
       con.execute('INSERT INTO overwerk_regels (datum,uren,uurloon,toeslag_pct,bruto,status,betaaldatum,periode_jaar,periode,opmerking,bron) VALUES (?,?,?,?,?,?,?,?,?,?,?)',r)
    elif 'overwerk_betalingen' in tables:
     for r in old.execute('SELECT datum,uren,uurloon,toeslag_pct,bruto,status,betaaldatum,opmerking FROM overwerk_betalingen'):
      if not con.execute("SELECT 1 FROM overwerk_regels WHERE datum=? AND bron='v15'",(r[0],)).fetchone():
       con.execute('INSERT INTO overwerk_regels (datum,uren,uurloon,toeslag_pct,bruto,status,betaaldatum,opmerking,bron) VALUES (?,?,?,?,?,?,?,?,?)',tuple(str(x) if i in (1,2,3,4) else x for i,x in enumerate(r))+('v15',))
    if 'loonperiode_kalender' in tables:
     for r in old.execute('SELECT jaar,periode,startdatum,einddatum FROM loonperiode_kalender'):
      validate_period(con,*r)
      con.execute('INSERT OR REPLACE INTO loonperiode_kalender VALUES (?,?,?,?)',r)
    audit('migratie',os.path.basename(source),'import',counts,{t:len(v) for t,v in planned.items()})
   reassign(con)
   messagebox.showinfo('Import voltooid','De gegevens zijn overgenomen.\nBack-up: '+backup_path+'\nControleer je loonperioden na de import.')
   dashboard()
  except Exception as ex:messagebox.showerror('Import mislukt',str(ex))
  finally:
   if old:old.close()
 ttk.Button(body,text='Kies oude gegevens.db en controleer import',command=run).pack(anchor='w',padx=24,pady=12)
def looncontrole():
 page('Looncontrole','Controleer netto verwacht tegenover ontvangen bedrag; nul betekent onbekend of niet geregistreerd, niet bewezen onbetaald.')
 today=date.today().isoformat()
 rows=[]
 for y,p,bruto,netto,ontvangen,d,op in con.execute('SELECT * FROM loon ORDER BY jaar DESC,periode DESC'):
  if not d or d>today:status='Toekomstig / datum ontbreekt'
  elif ontvangen is None or ontvangen==0:status='Ontvangst niet geregistreerd'
  elif netto is None or netto==0:status='Netto verwachting ontbreekt'
  elif abs(ontvangen-netto)<=0.01:status='Gelijk'
  else:status='Verschil, controleren'
  rows.append((y,p,d,round(netto or 0,2),round(ontvangen or 0,2),round((ontvangen or 0)-(netto or 0),2),status))
 cards([('Gelijk',str(sum(r[6]=='Gelijk' for r in rows))),('Verschil',str(sum(r[6]=='Verschil, controleren' for r in rows))),('Ontvangst onbekend',str(sum(r[6]=='Ontvangst niet geregistreerd' for r in rows)))])
 listing(['Jaar','Periode','Betaaldatum','Netto verwacht','Ontvangen','Verschil','Status'],rows)

def systeemcontrole():
 page('Systeemcontrole','Controleer USB-locatie, database en benodigde bestanden.')
 from pathlib import Path
 checks=[]
 checks.append(('Programmaversie','15'))
 checks.append(('Programmamap',BASE))
 checks.append(('Database',DB))
 checks.append(('SQLite integriteit',con.execute('PRAGMA integrity_check').fetchone()[0]))
 checks.append(('Database schrijfrechten','Ja' if os.access(DB,os.W_OK) else 'Nee'))
 checks.append(('Programmamap schrijfrechten','Ja' if os.access(BASE,os.W_OK) else 'Nee'))
 checks.append(('Excelbron','Aanwezig' if os.path.isfile(os.path.join(BASE,'bronbestand','Overzichtsstaat uren ingediend.xlsx')) else 'Ontbreekt'))
 for table in ('uren','loon','vakantiegeld','mutaties','bronvergelijking'):
  checks.append((table+' regels',str(con.execute('SELECT COUNT(*) FROM '+table).fetchone()[0])))
 listing(['Controle','Resultaat'],checks)
def settings():
 page('Instellingen, export en back-up','Alle data staat lokaal naast het programma in gegevens.db.')
 def save(v):
  try:
   values=[number(x) for x in v]
   if any(x<0 for x in values):raise ValueError('Waarden mogen niet negatief zijn')
   if values[0]<=0 or values[1]<=0 or values[2]<=0 or values[5]<=0:raise ValueError('Contracturen, daguren, uurloon en cao-referentie moeten groter dan nul zijn')
   for k,x in zip(['contracturen','daguren','uurloon','verlof_start','verlof_opbouw_jaar','cao_norm_week'],v):
    if number(x)<0:raise ValueError('Waarden moeten positief zijn')
    old=setting(k,'');audit('instellingen',k,'wijziging',old,x)
    con.execute('INSERT OR REPLACE INTO instellingen VALUES(?,?)',(k,str(number(x))))
   con.commit();dashboard()
  except Exception as ex:messagebox.showerror('Fout',str(ex))
 form(['Betaalde contracturen/week','Roosteruren/dag','Bruto uurloon','Verlof beginsaldo (indicatief)','Verlofopbouw uur/jaar (0=uit)','Cao-referentie uren/week'],[setting('contracturen','44'),setting('daguren','8.8'),setting('uurloon','22.264'),setting('verlof_start','145.725'),setting('verlof_opbouw_jaar','0'),setting('cao_norm_week','38')],save)
 def backup():
  path=filedialog.asksaveasfilename(defaultextension='.db',filetypes=[('SQLite database','*.db')])
  if path:
   if os.path.abspath(path)==os.path.abspath(DB):messagebox.showerror('Fout','Kies een ander bestand');return
   if os.path.exists(path) and not messagebox.askyesno('Back-up vervangen','Dit back-upbestand bestaat al. Vervangen?'):return
   if os.path.exists(path):
    messagebox.showerror('Back-up','Kies een nieuwe bestandsnaam; bestaande back-ups worden niet overschreven.');return
   safe_backup(con,path)
   messagebox.showinfo('Gereed','Back-up opgeslagen')
 def restore():
  path=filedialog.askopenfilename(title='Selecteer back-updatabase',filetypes=[('SQLite database','*.db')])
  if not path:return
  if os.path.abspath(path)==os.path.abspath(DB):messagebox.showerror('Fout','Kies een ander databasebestand.');return
  src=None
  try:
   validate_database(path)
   src=sqlite3.connect('file:'+path.replace('?', '%3F')+'?mode=ro',uri=True)
   if src.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('Beschadigde database')
   tables={r[0] for r in src.execute("SELECT name FROM sqlite_master WHERE type='table'")}
   required={'uren','loon','instellingen','vakantiegeld','mutaties','bronvergelijking'}
   if not (required|{'loonperiode_kalender','overwerk_regels'}).issubset(tables):raise ValueError('Deze back-up mist recente tabellen. Gebruik Overzetten oude versie.')
   for table in required|{'loonperiode_kalender','overwerk_regels'}:
    current=[(r[1],r[2]) for r in con.execute('PRAGMA table_info('+table+')')]
    incoming=[(r[1],r[2]) for r in src.execute('PRAGMA table_info('+table+')')]
    if current!=incoming:raise ValueError('Incompatibele tabelindeling: '+table)
   if not messagebox.askyesno('Herstellen','Dit vervangt ALLE huidige gegevens door de gekozen back-up. Eerst wordt een veiligheidskopie gemaakt. Doorgaan?'):return
   dest=os.path.join(BASE,'veiligheidskopie_voor_herstel_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.db')
   safe_backup(con,dest)
   src.backup(con);con.commit()
   # Old databases can miss optional tables
   for sql in ["CREATE TABLE IF NOT EXISTS vakantiegeld (jaar INTEGER,datum TEXT,bruto REAL,netto REAL,ontvangen REAL,opmerking TEXT,PRIMARY KEY(jaar,datum))","CREATE TABLE IF NOT EXISTS mutaties (tijdstip TEXT,onderdeel TEXT,sleutel TEXT,actie TEXT,oude_waarde TEXT,nieuwe_waarde TEXT)","CREATE TABLE IF NOT EXISTS bronvergelijking (datum TEXT PRIMARY KEY,excel_uren REAL,excel_overuren REAL,berekend_uren REAL,berekend_verschil REAL,status TEXT)"]:con.execute(sql)
   setup_periods(con);reassign(con)
   con.commit();messagebox.showinfo('Hersteld','Database hersteld. Veiligheidskopie: '+dest);dashboard()
  except Exception as ex:messagebox.showerror('Herstel mislukt',str(ex))
  finally:
   if src:src.close()
 def export():
  directory=filedialog.askdirectory()
  if not directory:return
  for name in ['uren','loon','vakantiegeld','mutaties','bronvergelijking','tvt_boekingen','overwerk_betalingen','overwerk_regels','loonperiode_kalender']:
   cur=con.execute('SELECT * FROM '+name)
   with open(os.path.join(directory,name+'.csv'),'w',encoding='utf-8-sig',newline='') as f:
    wr=csv.writer(f,delimiter=';');wr.writerow([d[0] for d in cur.description]);wr.writerows(cur.fetchall())
  messagebox.showinfo('Gereed','CSV-export opgeslagen')
 ttk.Button(body,text='Database-back-up maken',command=backup).pack(anchor='w',padx=24,pady=8)
 ttk.Button(body,text='Database herstellen uit back-up',command=restore).pack(anchor='w',padx=24,pady=8)
 ttk.Button(body,text='Exporteer alle tabellen naar CSV',command=export).pack(anchor='w',padx=24,pady=8)
 tk.Label(body,text='LET OP: loon- en verlofsaldi en overuren zijn nog niet volledig CAO/Excel-equivalent.\nControleer berekeningen voordat je deze gebruikt voor betalingen.',bg='#f2f6fb',fg='#a16207',justify='left').pack(anchor='w',padx=24,pady=14)
for label,fn in [('Dashboard',dashboard),('Contract en cao',contractinfo),('Loonindicatie',loonindicatie),('Urenregistratie',uren),('Loonperioden',loonperioden),('Overuren uitbetalen',overwerkbetaling),('Controle overwerk',overwerkcontrole),('TVT-register',tvt_register),('Overuren',overuren),('Verlof',verlof),('Loonbetalingen',loon),('Looncontrole',looncontrole),('Vakantiegeld',holidaypay),('Mutatiegeschiedenis',history),('Gegevenscontrole',controle),('Excel-formulecontrole',vergelijking),('Overzetten oude versie',migratie),('Systeemcontrole',systeemcontrole),('Instellingen & export',settings)]:
 tk.Button(navframe,text=label,command=fn,bg='#142a42',fg='white',activebackground='#28567a',activeforeground='white',anchor='w',padx=16,pady=14,bd=0,font=('Segoe UI',11)).pack(fill='x')
dashboard();root.mainloop()

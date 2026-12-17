"""V16 overwerk: exacte geldberekening en expliciete 28-dagen periode-indeling."""
from datetime import date,timedelta
from decimal import Decimal,ROUND_HALF_UP,InvalidOperation

def dec(value):
    try:
        d=Decimal(str(value).strip().replace(',','.'))
    except (InvalidOperation,ValueError):
        raise ValueError('Ongeldig getal')
    if not d.is_finite():raise ValueError('Getal moet eindig zijn')
    return d

def gross(hours,rate,percent):
    h,r,p=dec(hours),dec(rate),dec(percent)
    if not Decimal('0')<h<=Decimal('24'):raise ValueError('Uren moeten groter dan 0 en maximaal 24 zijn')
    if r<=0:raise ValueError('Uurloon moet positief zijn')
    if not Decimal('0')<=p<=Decimal('300'):raise ValueError('Toeslag moet tussen 0 en 300% liggen')
    return (h*r*(Decimal('1')+p/Decimal('100'))).quantize(Decimal('0.01'),rounding=ROUND_HALF_UP)

def period_for(day,anchor):
    """Period 1 starts at anchor, then consecutive 28-day blocks; 13 per cycle.
    Returns year of cycle start and period 1..13. Beyond 364 days requires
    manual verification, as this simplified cycle does not model a 53rd week.
    """
    if not anchor:return None
    d=date.fromisoformat(day);a=date.fromisoformat(anchor)
    if d<a:return None
    days=(d-a).days;cycle=days//364
    start=a+timedelta(days=cycle*364)
    return (start.year,((d-start).days//28)+1)

def migrate(db):
    db.execute('''CREATE TABLE IF NOT EXISTS overwerk_regels (
      id INTEGER PRIMARY KEY AUTOINCREMENT, datum TEXT NOT NULL, uren TEXT NOT NULL,
      uurloon TEXT NOT NULL, toeslag_pct TEXT NOT NULL, bruto TEXT NOT NULL,
      status TEXT NOT NULL, betaaldatum TEXT, periode_jaar INTEGER, periode INTEGER,
      opmerking TEXT, bron TEXT NOT NULL DEFAULT 'handmatig')''')
    if db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='overwerk_betalingen'").fetchone():
        old=db.execute('SELECT datum,uren,uurloon,toeslag_pct,bruto,status,betaaldatum,opmerking FROM overwerk_betalingen').fetchall()
        for row in old:
            d,h,r,p,oldgross,status,paid,note=row
            if db.execute("SELECT 1 FROM overwerk_regels WHERE datum=? AND bron='v15'",(d,)).fetchone():continue
            # Preserve historical stored amount, even if old float rounding differed.
            db.execute('''INSERT INTO overwerk_regels
              (datum,uren,uurloon,toeslag_pct,bruto,status,betaaldatum,opmerking,bron)
              VALUES (?,?,?,?,?,?,?,?,?)''',(d,str(h),str(r),str(p),str(oldgross),status,paid,note,'v15'))
    db.commit()

"""Expliciete, controleerbare loonperioden. Geen automatische 364-dagen rollover."""
from datetime import date

def setup(db):
    db.execute('''CREATE TABLE IF NOT EXISTS loonperiode_kalender
    (jaar INTEGER NOT NULL, periode INTEGER NOT NULL, startdatum TEXT NOT NULL,
     einddatum TEXT NOT NULL, PRIMARY KEY(jaar,periode))''')
    db.commit()

def validate(db,jaar,periode,start,eind):
    jaar=int(jaar);periode=int(periode)
    if not 1<=periode<=14:raise ValueError('Periode moet tussen 1 en 14 liggen')
    a=date.fromisoformat(start);b=date.fromisoformat(eind)
    if b<a:raise ValueError('Einddatum ligt voor startdatum')
    if (b-a).days>42:raise ValueError('Periode langer dan 43 dagen: controleer het rooster')
    overlap=db.execute('''SELECT jaar,periode FROM loonperiode_kalender
      WHERE NOT (einddatum<? OR startdatum>?) AND NOT (jaar=? AND periode=?)''',
      (start,eind,jaar,periode)).fetchone()
    if overlap:raise ValueError(f'Overlapping met {overlap[0]} periode {overlap[1]}')
    return jaar,periode,start,eind

def period_for(db,day):
    date.fromisoformat(day)
    rows=db.execute('''SELECT jaar,periode FROM loonperiode_kalender
      WHERE startdatum<=? AND einddatum>=?''',(day,day)).fetchall()
    if len(rows)>1:raise ValueError('Overlappende loonperioden in database')
    return tuple(rows[0]) if rows else None

def reassign(db):
    rows=db.execute('SELECT id,datum FROM overwerk_regels').fetchall()
    for rid,day in rows:
        period=period_for(db,day)
        db.execute('UPDATE overwerk_regels SET periode_jaar=?,periode=? WHERE id=?',
                   (period[0] if period else None,period[1] if period else None,rid))
    db.commit()

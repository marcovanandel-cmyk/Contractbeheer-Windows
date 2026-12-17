"""Read-only validation and safe database backups for portable use."""
import os,sqlite3
from pathlib import Path
from urllib.parse import quote
REQUIRED=('uren','loon','instellingen','vakantiegeld','mutaties','bronvergelijking','overwerk_regels')

def read_only(path):
    p=Path(path).resolve()
    if not p.is_file():raise ValueError('Databasebestand bestaat niet')
    return sqlite3.connect('file:'+quote(str(p),safe='/')+'?mode=ro',uri=True)

def validate_database(path,required=REQUIRED):
    con=read_only(path)
    try:
        if con.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('Database beschadigd')
        tables={r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        missing=set(required)-tables
        if missing:raise ValueError('Tabellen ontbreken: '+', '.join(sorted(missing)))
        return {t:con.execute('SELECT COUNT(*) FROM "'+t+'"').fetchone()[0] for t in required}
    finally:con.close()

def backup(con,target):
    target=Path(target).resolve()
    if target.exists():raise FileExistsError('Back-updoel bestaat al; kies een andere naam')
    if not target.parent.is_dir():raise ValueError('Back-upmap bestaat niet')
    tmp=target.with_name(target.name+'.partial')
    if tmp.exists():raise FileExistsError('Tijdelijk back-upbestand bestaat al')
    try:
        dest=sqlite3.connect(str(tmp))
        try:con.backup(dest)
        finally:dest.close()
        validate_database(tmp)
        os.replace(tmp,target)
    finally:
        if tmp.exists():tmp.unlink()
    return str(target)

"""Pergamin — publiczny wykaz książek oczekujących na zakup (tylko odczyt)."""
from __future__ import annotations
import hashlib, json, re, time, os
from datetime import datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parent
SITE=ROOT/'docs'
PATTERN=re.compile(r'^zakup(?: \((\d+)\))?\.json$',re.IGNORECASE)

def load_purchase(path:Path)->list[dict]:
    rows=json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(rows,list) or len(rows)>30000: raise ValueError('Nieprawidłowa lista zakupu.')
    result=[]
    for i,row in enumerate(rows,1):
        if not isinstance(row,dict): raise ValueError(f'Nieprawidłowy rekord {i}.')
        title,author=row.get('title'),row.get('author')
        if not isinstance(title,str) or not title.strip() or not isinstance(author,str) or not author.strip():
            raise ValueError(f'Brak tytułu lub autora w rekordzie {i}.')
        cover=row.get('cover') or ''
        if not isinstance(cover,str) or not cover.startswith(('https://','http://')): cover=''
        result.append({'title':title.strip(),'author':author.strip(),'cover':cover,'time':str(row.get('time') or '')})
    return result

def checksum_purchase(books:list[dict])->str:
    return hashlib.sha256(json.dumps(books,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def latest_purchase(folder:Path,logger=None):
    if not folder.is_dir(): return None
    candidates=[p for p in folder.iterdir() if p.is_file() and PATTERN.fullmatch(p.name)]
    candidates.sort(key=lambda p:(p.stat().st_mtime_ns,p.name),reverse=True)
    for path in candidates:
        try:
            a=path.stat(); time.sleep(.3); b=path.stat()
            if (a.st_size,a.st_mtime_ns)!=(b.st_size,b.st_mtime_ns):
                if logger: logger('Zakup: plik w trakcie zapisu: '+path.name)
                continue
            books=load_purchase(path)
            c=path.stat()
            if (b.st_size,b.st_mtime_ns)!=(c.st_size,c.st_mtime_ns): continue
            return path,books,b.st_mtime_ns
        except (OSError,ValueError,TypeError,UnicodeError) as e:
            if logger: logger('Zakup: pomijam niepoprawny '+path.name+': '+str(e)[:250])
    return None

def purchase_payload(books,name,mtime):
    data={'meta':{'sourceDateDisplay':datetime.fromtimestamp(mtime).strftime('%d.%m.%Y, %H:%M'),'sourceFile':name,'count':len(books)},'books':books}
    payload=json.dumps(data,ensure_ascii=False,separators=(',',':'))
    for a,b in [('<','\\u003c'),('>','\\u003e'),('&','\\u0026'),('\u2028','\\u2028'),('\u2029','\\u2029')]: payload=payload.replace(a,b)
    return 'window.JOOS71_PURCHASE = '+payload+';\n'

def write_purchase_site(books,name,mtime):
    SITE.mkdir(parents=True,exist_ok=True)
    dst=SITE/'zakup-data.js'; tmp=dst.with_suffix('.tmp')
    tmp.write_text(purchase_payload(books,name,mtime),encoding='utf-8'); os.replace(tmp,dst)

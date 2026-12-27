import hashlib,os,sqlite3,stat,time
from pathlib import Path
from contextlib import closing
def connect(db):
    if not db:raise ValueError("Select a catalog database.")
    c=sqlite3.connect(db,timeout=10)
    c.execute("PRAGMA foreign_keys=ON")
    c.executescript("""CREATE TABLE IF NOT EXISTS scans(id INTEGER PRIMARY KEY,label TEXT NOT NULL,root TEXT NOT NULL,started REAL NOT NULL,complete INTEGER DEFAULT 0);
    CREATE TABLE IF NOT EXISTS files(scan INTEGER REFERENCES scans(id),path TEXT,size INTEGER,mtime INTEGER,identity TEXT,sha TEXT,PRIMARY KEY(scan,path));""")
    return c
def linked(p):
    s=p.lstat()
    return p.is_symlink() or bool(getattr(s,"st_file_attributes",0)&getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",0))
def identity(s):return f"{s.st_dev}:{s.st_ino}:{s.st_ctime_ns}"
def fingerprint(path,cancel):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            if cancel():raise InterruptedError("Scan interrupted.")
            h.update(chunk)
    return h.hexdigest()
def scan(db,folder,label,cancel=lambda:False,resume=True):
    if not folder or not label.strip():raise ValueError("Choose source and unique drive label.")
    root=Path(folder)
    if not root.is_dir() or linked(root):raise ValueError("Select a regular directory.")
    root=root.resolve();label=label.strip()
    if not db or Path(db).resolve().is_relative_to(root):raise ValueError("Catalog database must be outside source.")
    seen=set();hashed=reused=skipped=0;errors=[]
    with closing(connect(db)) as c:
        row=c.execute("SELECT id,root FROM scans WHERE label=? AND complete=0 ORDER BY id DESC LIMIT 1",(label,)).fetchone() if resume else None
        if row and row[1]!=str(root):raise ValueError("Interrupted scan has a different root. Choose original root or a new label.")
        if row:run=row[0]
        else:
            run=c.execute("INSERT INTO scans(label,root,started) VALUES(?,?,?)",(label,str(root),time.time())).lastrowid;c.commit()
        def fail(e):errors.append(str(e))
        try:
            for base,dirs,files in os.walk(root,onerror=fail,followlinks=False):
                if cancel():raise InterruptedError()
                for d in dirs[:]:
                    try:
                        if linked(Path(base)/d):dirs.remove(d);skipped+=1
                    except OSError as e:dirs.remove(d);errors.append(str(e))
                for name in sorted(files):
                    if cancel():raise InterruptedError()
                    p=Path(base)/name
                    try:
                        if linked(p) or not p.is_file():skipped+=1;continue
                        before=p.stat();rel=p.relative_to(root).as_posix()
                        cached=c.execute("SELECT size,mtime,identity,sha FROM files WHERE scan=? AND path=?",(run,rel)).fetchone()
                        key=(before.st_size,before.st_mtime_ns,identity(before))
                        if cached and tuple(cached[:3])==key:sha=cached[3];reused+=1
                        else:
                            sha=fingerprint(p,cancel);after=p.stat()
                            if key!=(after.st_size,after.st_mtime_ns,identity(after)):raise OSError("File changed during scan: "+rel)
                            hashed+=1
                        c.execute("INSERT OR REPLACE INTO files VALUES(?,?,?,?,?,?)",(run,rel,*key,sha));c.commit();seen.add(rel)
                    except OSError as e:
                        if isinstance(e,InterruptedError):raise
                        errors.append(str(e))
        except (InterruptedError,KeyboardInterrupt):return f"Interrupted; session {run}, hashed {hashed}, reused {reused}. Checkpoints saved."
        if errors:return f"INCOMPLETE session {run}; {len(errors)} errors. Resume after resolving.\n"+"\n".join(errors[:50])
        for (rel,) in c.execute("SELECT path FROM files WHERE scan=?",(run,)).fetchall():
            if rel not in seen:c.execute("DELETE FROM files WHERE scan=? AND path=?",(run,rel))
        c.execute("UPDATE scans SET complete=1 WHERE id=?",(run,));c.commit()
        return f"Complete session {run}: {len(seen)} files, {hashed} hashed, {reused} reused, {skipped} links/special entries skipped."
def catalog(db):
    with closing(connect(db)) as c:
        rows=c.execute("SELECT s.id,s.label,s.root,s.complete,COUNT(f.path),s.started FROM scans s LEFT JOIN files f ON f.scan=s.id GROUP BY s.id ORDER BY s.id DESC").fetchall()
    return "\n".join(f"{r[0]} | {r[1]} | {r[2]} | {'complete' if r[3] else 'partial'} | {r[4]} files | {time.strftime('%Y-%m-%d %H:%M',time.localtime(r[5]))}" for r in rows) or "No scans."
def duplicates(db):
    with closing(connect(db)) as c:
        rows=c.execute("SELECT s.label,s.id,f.path,f.size,f.sha FROM files f JOIN scans s ON s.id=f.scan WHERE s.id IN (SELECT MAX(id) FROM scans WHERE complete=1 GROUP BY label) ORDER BY f.sha,s.label,f.path").fetchall()
    groups={}
    for label,run,path,size,sha in rows:groups.setdefault((size,sha),[]).append((label,run,path))
    result=["Historical results; reconnect and recheck before relying on them. Latest complete scan per label."]
    for (size,sha),items in groups.items():
        if len({x[0] for x in items})<2:continue
        result.append(f"\n{size} bytes | {sha}");result.extend(f"  {label} [scan {run}]: {path}" for label,run,path in items)
    return "\n".join(result) if len(result)>1 else result[0]+"\nNo cross-drive duplicates."

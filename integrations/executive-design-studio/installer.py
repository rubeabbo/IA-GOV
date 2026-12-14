"""Selective, reversible global runtime installation. Never edits Agency caches."""
import argparse
import datetime
import hashlib
import json
import re
import shutil
from pathlib import Path

SRC=Path(__file__).resolve().parent
VERSION='1.2.0'
BLOCK='''<!-- EDS v1.2 -->
Para presentaciones ejecutivas, propuestas visuales o rediseño de diapositivas, usá EXECUTIVE DESIGN STUDIO, marca independiente. Un encargo a “EDS” o “Executive Design Studio” activa el flujo desde cualquier proyecto. Arquitecto coordina en la sesión principal y selecciona especialistas; Cerbero audita. Leé ~/.codex/executive-design-studio/OPERACION.md y convocatoria.md. Al comenzar cada encargo consultá novedades y estados MEREVA con conectores autorizados y aplicá el snapshot privado al CLI eds.py; si no hay conexión, declaralo y continuá localmente con sincronización pendiente. “EDS, aprendé de esta presentación” procesa el adjunto/ruta/enlace autorizado mediante el mismo flujo; un insumo temporal no se vuelve memoria duradera. Aplicá principios transferibles de PPTeador, sin universalizar Salud, paletas o geometrías. El agente prepara los insumos internos: no pedir JSON, estética ni selección de especialistas al usuario. Figma sólo consulta; no publicar originales, corpus ni memoria privada. Prevalece el encargo actual.
<!-- /EDS -->
'''


def sha(data):return hashlib.sha256(data).hexdigest()


def plan(home):
    home=Path(home);root=home/'.codex/executive-design-studio'
    files={}
    names=['memory.py','mereva.py','eds.py','installer.py','OPERACION.md','convocatoria.md','README.md','NOTICE.md','requirements.txt','schemas.json']
    for name in names:
        p=SRC/name
        if p.exists():files[root/name]=p.read_bytes()
    for p in sorted((SRC/'motor-2').rglob('*')):
        if p.is_file() and p.suffix in {'.py','.md','.txt','.json'} and '__pycache__' not in p.parts and 'tests' not in p.parts:
            files[root/'motor-2'/p.relative_to(SRC/'motor-2')]=p.read_bytes()
    gov=home/'.codex/AGENTS.md'
    old=gov.read_text(encoding='utf-8-sig') if gov.exists() else ''
    matches=list(re.finditer(r'<!-- EDS v[^>]+-->.*?<!-- /EDS -->\s*',old,re.S))
    if len(matches)>1:raise ValueError('Multiple EDS blocks; resolve rather than overwrite unrelated instructions')
    if '<!-- EDS' in old and not matches:raise ValueError('Malformed EDS block; refusing to duplicate guidance')
    # Catalog installer owns the versioned cross-component routing when present.
    # A standalone runtime install supplies a fallback, without fighting that owner.
    if matches and old[matches[0].start():].startswith('<!-- EDS v1.2 -->'):
        text=old
    else:
        text=(old[:matches[0].start()]+BLOCK+old[matches[0].end():]) if matches else old+'\n'+BLOCK
    files[gov]=text.encode('utf8')
    return {p:b for p,b in files.items() if not p.exists() or p.read_bytes()!=b}


def install(home=Path.home(),apply=False):
    home=Path(home);edits=plan(home)
    result={'version':VERSION,'changes':len(edits),'paths':[str(p) for p in edits]}
    if not apply or not edits:return result
    stamp=datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    backup=home/'EDS-backups'/('integration-'+stamp)
    backup.mkdir(parents=True)
    records=[]
    for i,(p,b) in enumerate(edits.items()):
        old=p.read_bytes() if p.exists() else None
        if old is not None:(backup/str(i)).write_bytes(old)
        records.append({'path':str(p),'copy':str(i) if old is not None else None,
                        'before':sha(old) if old is not None else None,'installed':sha(b)})
    manifest={'schema':1,'version':VERSION,'records':records}
    (backup/'restore.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
    written=[]
    try:
        for (p,b),r in zip(edits.items(),records):
            current=p.read_bytes() if p.exists() else None
            if (sha(current) if current is not None else None)!=r['before']:
                raise RuntimeError('File changed during installation: '+str(p))
            p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b);written.append(r)
        if any(sha(Path(r['path']).read_bytes())!=r['installed'] for r in records):raise RuntimeError('Readback mismatch')
    except Exception:
        # Only our writes, and only while still equal to the installed hash.
        for r in reversed(written):
            p=Path(r['path'])
            if p.exists() and sha(p.read_bytes())==r['installed']:
                if r['copy'] is None:p.unlink()
                else:p.write_bytes((backup/r['copy']).read_bytes())
        raise
    result['backup']=str(backup);return result


def restore(manifest_path,apply=False):
    manifest_path=Path(manifest_path);backup=manifest_path.parent
    manifest=json.loads(manifest_path.read_text(encoding='utf8'));out=[]
    for r in reversed(manifest['records']):
        p=Path(r['path'])
        if not p.exists() or sha(p.read_bytes())!=r['installed']:
            out.append({'path':str(p),'status':'protected_later_change_or_absent'});continue
        original=(backup/r['copy']).read_bytes() if r['copy'] is not None else None
        if original is not None and sha(original)!=r['before']:raise ValueError('Backup hash mismatch')
        if apply:
            if original is None:p.unlink()
            else:p.write_bytes(original)
        out.append({'path':str(p),'status':'restored' if apply else 'would_restore'})
    return out


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--home',type=Path,default=Path.home())
    ap.add_argument('--apply',action='store_true');ap.add_argument('--restore',type=Path)
    a=ap.parse_args();print(json.dumps(restore(a.restore,a.apply) if a.restore else install(a.home,a.apply),indent=2))

"""On-demand EDS CLI. An agent prepares internal structured data, not the user."""
import argparse
import importlib.util
import json
import sys
from pathlib import Path
from memory import Memory, digest
from mereva import apply_snapshot, plan_writes

ROOT = Path(__file__).resolve().parent


def emit(value):
    print(json.dumps(value, ensure_ascii=False, indent=2))


def cli(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--db', type=Path, default=ROOT/'private'/'memory.sqlite3')
    sub = ap.add_subparsers(dest='command', required=True)
    def context(p):
        p.add_argument('--client', default='')
        p.add_argument('--project', default='')
        p.add_argument('--synthetic', action='store_true')
    def query(p):
        context(p)
        p.add_argument('--purpose', required=True)
        p.add_argument('--audience', required=True)
        p.add_argument('--relation', required=True)
    p = sub.add_parser('learn'); p.add_argument('paths', nargs='+', type=Path); context(p)
    p.add_argument('--scope', choices=['general','rube','client','project'], default='project')
    p.add_argument('--temporary', action='store_true'); p.add_argument('--purpose', default=''); p.add_argument('--audience', default='')
    p = sub.add_parser('describe'); p.add_argument('id')
    p = sub.add_parser('pattern'); p.add_argument('annotation', type=Path)
    p = sub.add_parser('annotate'); p.add_argument('annotation', type=Path)
    p = sub.add_parser('library'); p.add_argument('query'); p.add_argument('--limit',type=int,default=5)
    p = sub.add_parser('state'); p.add_argument('id'); p.add_argument('status'); p.add_argument('--reason', required=True); p.add_argument('--page', type=int)
    p = sub.add_parser('retrieve'); query(p); p.add_argument('--approved-only', action='store_true')
    p = sub.add_parser('start'); query(p); p.add_argument('--snapshot', type=Path)
    p = sub.add_parser('sync'); context(p); p.add_argument('snapshot', type=Path)
    p = sub.add_parser('sync-plan'); p.add_argument('snapshot', type=Path)
    p = sub.add_parser('queue'); p.add_argument('metadata', type=Path)
    p = sub.add_parser('ack'); p.add_argument('id'); p.add_argument('receipt', type=Path)
    p = sub.add_parser('decide'); context(p); p.add_argument('key'); p.add_argument('value')
    p.add_argument('--scope', choices=['general','rube','client','project'], required=True)
    p.add_argument('--explicit-global', action='store_true'); p.add_argument('--rejected', action='store_true')
    p = sub.add_parser('recall'); context(p)
    p = sub.add_parser('export'); p.add_argument('target', type=Path)
    p = sub.add_parser('rebuild'); p.add_argument('source', type=Path); p.add_argument('target', type=Path)
    p = sub.add_parser('seed-ppteador'); p.add_argument('root', type=Path)
    p = sub.add_parser('import-criteria'); p.add_argument('path', type=Path); p.add_argument('--client',default='legacy-local')
    p = sub.add_parser('build'); query(p); p.add_argument('task', type=Path); p.add_argument('output', type=Path)
    args = ap.parse_args(argv)
    read = lambda p: json.loads(p.read_text(encoding='utf-8-sig'))
    if args.command == 'rebuild':
        mem = Memory.rebuild(args.source, args.target); mem.close(); emit({'rebuilt': str(args.target)}); return
    mem = Memory(args.db)
    try:
        cmd = args.command
        ctx = {k:getattr(args,k) for k in ('client','project') if hasattr(args,k)}
        if cmd == 'learn':
            results = []
            for p in args.paths:
                try:
                    results.append({'path': str(p), **mem.ingest(p, scope=args.scope, **ctx, purpose=args.purpose,
                       audience=args.audience, synthetic=args.synthetic, persistent=not args.temporary)})
                except Exception as exc:
                    results.append({'path':str(p), 'error':str(exc)})
            emit(results)
        elif cmd == 'describe': emit(mem.describe(args.id))
        elif cmd == 'pattern':
            data=read(args.annotation); rid=data.pop('resource_id'); emit({'pattern_id':mem.add_pattern(rid, **data)})
        elif cmd == 'annotate':
            data=read(args.annotation);rid=data.pop('resource_id');emit(mem.annotate(rid,**data))
        elif cmd == 'library':emit(mem.library(args.query,limit=args.limit))
        elif cmd == 'state': mem.set_status(args.id,args.status,reason=args.reason,page=args.page); emit({'updated':args.id})
        elif cmd in {'retrieve','start','build'}:
            sync = None
            if cmd == 'start':
                sync = apply_snapshot(mem,read(args.snapshot),**ctx) if args.snapshot else {'status':'pending_connector_read', 'offline':True,
                        'instruction':'Coordinator must read authorized MEREVA connectors now; local retrieval remains available.'}
            patterns=mem.retrieve(purpose=args.purpose,audience=args.audience,relation=args.relation,**ctx,
                                  synthetic=args.synthetic,approved_only=getattr(args,'approved_only',False))
            if cmd == 'build':
                sys.path.insert(0,str(ROOT/'motor-2'))
                import run
                result=run.main(args.task,args.output,retrieved_patterns=patterns)
                output_path=Path(str(args.output)+'.pptx')
                output_hash=digest(output_path.read_bytes()) if output_path.exists() else ''
                applied=[]
                for row in result:
                    application=row.get('pattern_application')
                    if application:
                        applied.append(mem.usage(application.get('id',application.get('pattern_id')),
                             project=args.project,page=application.get('page',row.get('page')),
                             effect=application.get('effect','structural relationship applied'),output_hash=output_hash))
                emit({'result':result, 'retrieved_ids':[p['id'] for p in patterns], 'usage_ids':applied,'output_hash':output_hash})
            else:
                emit({'sync':sync,'patterns':patterns,'decisions':mem.recall(**ctx),'pending_sync':mem.pending(),
                      'curator_study_candidates':mem.library(args.purpose),
                      'library_boundary':'Study privately, then create a separate scoped abstraction; never copy client material.'})
        elif cmd == 'sync': emit(apply_snapshot(mem,read(args.snapshot),**ctx))
        elif cmd == 'sync-plan': emit(plan_writes(mem,read(args.snapshot)))
        elif cmd == 'queue': emit({'id':mem.queue(read(args.metadata))})
        elif cmd == 'ack': mem.ack(args.id,read(args.receipt)); emit({'acknowledged':args.id})
        elif cmd == 'decide': emit({'decision_id':mem.decide(args.key,args.value,scope=args.scope,**ctx,
                                  explicit_global=args.explicit_global,rejected=args.rejected)})
        elif cmd == 'recall': emit(mem.recall(**ctx))
        elif cmd == 'export': mem.export(args.target); emit({'exported_private':str(args.target)})
        elif cmd == 'seed-ppteador': emit({'imported':mem.seed_ppteador(args.root)})
        elif cmd == 'import-criteria': emit({'imported':mem.import_criteria(args.path,client=args.client)})
    finally:
        mem.close()


if __name__ == '__main__':
    cli()

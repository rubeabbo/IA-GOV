"""An isolated synthetic acceptance experiment, never real editorial memory."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'motor-2'))
from memory import Memory,digest
from engine import Page,produce
import run


def prepare(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    task={'purpose':'decision','audience':'executive','slides':[{
      'title':'¿QUÉ PRUEBAS SOSTIENEN LA DECISIÓN?', 'section':'Ensayo sintético', 'relation':'convergence',
      'items':[['Funcionamiento','Los casos de aceptación completan el recorrido.'],
               ['Operación','La recuperación está documentada y es reversible.'],
               ['Datos','Las unidades y el corte de medición son explícitos.']],
      'decision':'DECIDIR SI SE LIBERA', 'source':'Caso sintético para comprobar aprendizaje; sin datos reales.'}]}
    (out/'task.json').write_text(json.dumps(task,ensure_ascii=False,indent=2),encoding='utf8')
    before=run.main(out/'task.json',out/'before')
    # An independent synthetic reference: different words, measured native boxes.
    page=Page('FFF9EF',relation='convergence')
    page.text(48,24,864,24,'REFERENCIA SINTÉTICA · GEOMETRÍA REUTILIZABLE',14,'b','7A3120',role='section')
    page.text(48,78,864,75,'TRES EVIDENCIAS CONFLUYEN EN UNA RESOLUCIÓN',31,'b','17333C',role='title')
    for i,(label,detail) in enumerate([('Prueba A','Una condición comprobada.'),('Prueba B','Una segunda condición.'),('Prueba C','Una tercera condición.')]):
        page.node('source-'+str(i),58,174+99*i,292,85,label,detail=detail,fill='FFF9EF',color='17333C')
    page.node('resolution',594,264,316,108,'RESOLUCIÓN',kind='decision',fill='7A3120',color='FFF9EF',size=24)
    for i in range(3):page.edge('source-'+str(i),'resolution','7A3120',end=(594,283+35*i))
    page.text(48,490,864,30,'Fuente y contenido completamente sintéticos.',14,'r','17333C',role='source')
    produce([[('reference',page)]],out/'reference')
    irrelevant=Page('FFF9EF');irrelevant.text(48,100,864,180,'UN RANKING NO EXPLICA CONVERGENCIA',34,'b','17333C')
    produce([[('irrelevant',irrelevant)]],out/'irrelevant')
    mem=Memory(out/'synthetic.sqlite3')
    try:
        rid=mem.ingest(out/'reference.pptx',scope='project',client='synthetic',project='acceptance',synthetic=True,
                       purpose='decision',audience='executive')['id']
        (out/'reference-objects.json').write_text(json.dumps(mem.describe(rid),ensure_ascii=False,indent=2),encoding='utf8')
        state={'reference_id':rid,'task_hash':digest((out/'task.json').read_bytes()),'before':before,'isolated':True}
        (out/'prepared.json').write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf8')
    finally:mem.close()
    print(json.dumps({'prepared':str(out),'reference_id':rid},ensure_ascii=False))


def finish(out,annotation):
    out=Path(out);state=json.loads((out/'prepared.json').read_text(encoding='utf8'))
    mem=Memory(out/'synthetic.sqlite3');ctx=dict(purpose='decision',audience='executive',relation='convergence',
                                             client='synthetic',project='acceptance',synthetic=True)
    try:
        card=json.loads(Path(annotation).read_text(encoding='utf8'))
        assert card.pop('resource_id')==state['reference_id']
        pattern=mem.add_pattern(state['reference_id'],**card)
        found=mem.retrieve(**ctx);assert [x['id'] for x in found]==[pattern]
        after=run.main(out/'task.json',out/'after',retrieved_patterns=found)
        assert after[0]['pattern_application']['id']==pattern
        assert after[0]['semantic']['paragraph_independent']
        assert after[0]['signature']!=state['before'][0]['signature']
        # A newly ingested but irrelevant presentation is a negative control.
        other=mem.ingest(out/'irrelevant.pptx',scope='project',client='synthetic',project='acceptance',synthetic=True)['id']
        wrong_id=mem.add_pattern(other,page=1,purpose='ranking',audience='executive',relation='ranking',
              observation='A ranking reference does not show evidence merging',interpretation='Irrelevant to convergence',
              evidence={'page':1},apply_when='Order comparable values',avoid_when='Explain a joint prerequisite',
              example='A ranked list',counterexample='Several prerequisites into one decision')
        same=run.main(out/'task.json',out/'after-irrelevant',retrieved_patterns=mem.retrieve(**ctx))
        irrelevant_pattern=json.loads(mem.db.execute('SELECT data FROM patterns WHERE id=?',(wrong_id,)).fetchone()['data'])
        candidates=mem.retrieve(**ctx)+[irrelevant_pattern]
        reverse=run.main(out/'task.json',out/'after-reversed',retrieved_patterns=list(reversed(candidates)))
        assert same[0]['signature']==after[0]['signature']==reverse[0]['signature']
        assert same[0]['content_signature']==after[0]['content_signature']==reverse[0]['content_signature']
        mem.usage(pattern,project='acceptance',page=1,effect=after[0]['pattern_application']['effect'],
                  output_hash=digest((out/'after.pptx').read_bytes()))
        mem.export(out/'pre-withdraw-synthetic.jsonl')
        mem.set_status(state['reference_id'],'withdrawn',reason='Synthetic withdrawal control')
        assert not mem.retrieve(**ctx)
        export=out/'synthetic-portable.jsonl';mem.export(export)
        rebuilt=Memory.rebuild(export,out/'synthetic-rebuilt.sqlite3')
        try:assert not rebuilt.retrieve(**ctx)
        finally:rebuilt.close()
        report={'status':'PASS','synthetic_only':True,'pattern_id':pattern,'same_task_hash':state['task_hash'],
                'before_relation':state['before'][0]['relation'],'after_relation':after[0]['relation'],
                'before_semantic':state['before'][0]['semantic'],'after_semantic':after[0]['semantic'],
                'geometry_changed':True,'irrelevant_did_not_change':True,'reversed_order_did_not_change':True,
                'withdrawal_excludes_future_results':True,'rebuild_preserves_withdrawal':True,
                'applied_pattern':after[0]['pattern_application'],
                'limit':'Native PowerPoint render, visual review and edit test must be recorded separately.'}
        (out/'acceptance.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
        print(json.dumps(report,ensure_ascii=False,indent=2))
    finally:mem.close()


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('mode',choices=['prepare','finish']);ap.add_argument('output',type=Path)
    ap.add_argument('--annotation',type=Path);a=ap.parse_args()
    prepare(a.output) if a.mode=='prepare' else finish(a.output,a.annotation)

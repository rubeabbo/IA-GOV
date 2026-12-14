import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from memory import Memory, extract, digest
from mereva import apply_snapshot, plan_writes
from installer import install, restore


def deck(path, title='Synthetic evidence'):
    from pptx import Presentation
    from pptx.util import Inches
    d=Presentation();s=d.slides.add_slide(d.slide_layouts[6])
    s.shapes.add_textbox(Inches(1),Inches(1),Inches(8),Inches(1)).text=title
    d.save(path)


class MemoryBehavior(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.mem=Memory(self.root/'memory.sqlite3');self.p=self.root/'input.pptx';deck(self.p)
        self.ctx=dict(scope='project',client='one',project='trial',synthetic=True)

    def tearDown(self):
        self.mem.close();self.tmp.cleanup()

    def learn(self, **kwargs):return self.mem.ingest(self.p,**{**self.ctx,**kwargs})

    def pattern(self,rid,**kwargs):
        values=dict(page=1,purpose='decision',audience='executive',relation='convergence',
                    observation='Three input nodes join one decision',interpretation='Converging evidence',
                    evidence={'page':1},apply_when='Independent evidence supports one decision',
                    avoid_when='Do not imply temporal stages',example='Three checks to release',
                    counterexample='A chronological process',layout={'template':'convergence'})
        return self.mem.add_pattern(rid,**{**values,**kwargs})

    def query(self,**kwargs):
        return self.mem.retrieve(**{**dict(client='one',project='trial',synthetic=True,
                      purpose='decision',audience='executive',relation='convergence'),**kwargs})

    def test_identical_read_does_not_extract_or_add_events(self):
        first=self.learn();count=self.mem.db.execute('SELECT count(*) FROM events').fetchone()[0]
        second=self.learn();self.assertEqual(first['id'],second['id']);self.assertFalse(second['changed'])
        self.assertEqual(count,self.mem.db.execute('SELECT count(*) FROM events').fetchone()[0])

    def test_duplicate_blobs_keep_independent_revision_and_approval(self):
        first=self.learn(status='approved');copy=self.root/'copy.pptx';shutil.copyfile(self.p,copy)
        other=self.mem.ingest(copy,**self.ctx,status='rejected');self.assertTrue(other['duplicate'])
        self.assertNotEqual(first['id'],other['id'])
        self.assertEqual(1,self.mem.db.execute('SELECT count(*) FROM blobs').fetchone()[0])
        deck(copy,'Revised copy');self.mem.ingest(copy,**self.ctx)
        self.assertEqual(1,self.mem.get_resource(first['id'])['current_version'])
        self.assertEqual('approved',self.mem.get_resource(first['id'])['status'])
        self.assertEqual('rejected',self.mem.get_resource(other['id'])['status'])

    def test_revision_keeps_history_and_invalidates_old_patterns(self):
        r=self.learn(status='approved');self.pattern(r['id']);deck(self.p,'Different evidence')
        new=self.learn();self.assertEqual(2,new['version']);self.assertEqual('reference',new['status'])
        self.assertEqual([],self.query());self.assertEqual(2,len(self.mem.describe(r['id'])['versions']))

    def test_withdrawal_is_not_undone_by_rereading_or_revision(self):
        r=self.learn();self.pattern(r['id']);self.mem.set_status(r['id'],'withdrawn',reason='Explicit withdrawal')
        self.learn();self.assertEqual([],self.query());deck(self.p,'Revision');self.learn()
        self.assertEqual('withdrawn',self.mem.get_resource(r['id'])['status'])

    def test_reference_is_studyable_but_not_approved(self):
        r=self.learn();self.pattern(r['id']);self.assertEqual(1,len(self.query()))
        self.assertFalse(self.query()[0]['eligible_as_approved_model']);self.assertEqual([],self.query(approved_only=True))

    def test_page_approval_cannot_skip_render_review(self):
        r=self.learn();self.pattern(r['id'])
        with self.assertRaises(ValueError):self.mem.set_status(r['id'],'approved',reason='Attempt',page=1)
        with self.assertRaises(ValueError):self.pattern(r['id'],status='approved')

    def test_incomplete_and_rejected_never_approved_models(self):
        r=self.learn(status='incomplete')
        with self.assertRaises(ValueError):self.pattern(r['id'],status='approved',quality={'render_reviewed':True})
        self.pattern(r['id']);self.assertEqual([],self.query())

    def test_privacy_filters_project_client_and_synthetic(self):
        r=self.learn();self.pattern(r['id'])
        self.assertEqual([],self.query(client='two'));self.assertEqual([],self.query(project='other'))
        self.assertEqual([],self.query(synthetic=False));self.assertEqual([],self.query(relation='ranking'))

    def test_temporary_input_leaves_no_events(self):
        self.learn(persistent=False);self.assertEqual(0,self.mem.db.execute('SELECT count(*) FROM events').fetchone()[0])

    def test_global_and_local_decisions_precedence_and_new_session(self):
        with self.assertRaises(ValueError):self.mem.decide('labels','global',scope='rube')
        self.mem.decide('labels','show units',scope='rube',explicit_global=True)
        self.mem.decide('labels','include uncertainty',scope='project',client='one',project='trial')
        self.assertEqual('include uncertainty',self.mem.recall(client='one',project='trial')['labels']['value'])
        self.assertEqual('show units',self.mem.recall(client='one',project='other')['labels']['value'])
        fresh=Memory(self.root/'memory.sqlite3')
        try:self.assertEqual('show units',fresh.recall(client='different',project='fresh')['labels']['value'])
        finally:fresh.close()

    def test_export_rebuild_retains_rejections_history_and_outbox(self):
        r=self.learn();self.pattern(r['id']);self.mem.set_status(r['id'],'withdrawn',reason='Withdraw')
        self.mem.decide('c','new',scope='rube',explicit_global=True)
        q=self.mem.queue({'id':'D-'+('a'*20),'kind':'decision_metadata','decision_code':'integration-ready','version':1})
        out=self.root/'portable.jsonl';self.mem.export(out);rebuilt=Memory.rebuild(out,self.root/'rebuilt.sqlite3')
        try:
            self.assertEqual('withdrawn',rebuilt.get_resource(r['id'])['status'])
            self.assertEqual(q,rebuilt.pending()[0]['id']);self.assertEqual('new',rebuilt.recall()['c']['value'])
        finally:rebuilt.close()

    def test_correction_supersedes_pattern(self):
        r=self.learn();old=self.pattern(r['id']);new=self.pattern(r['id'],supersedes=old,interpretation='Corrected relation')
        self.assertEqual([new],[x['id'] for x in self.query()])

    def test_scanned_pdf_does_not_invent_fonts_or_values(self):
        from PIL import Image,ImageDraw
        p=self.root/'scan.pdf';im=Image.new('RGB',(500,300),'white');ImageDraw.Draw(im).rectangle((20,20,100,80),fill='black');im.save(p)
        data=extract(p);self.assertTrue(data['pages'][0]['rasterized_or_no_text'])
        self.assertEqual([],data['pages'][0]['fonts_observed']);self.assertFalse(data['editable_objects'])

    def test_safe_reader_rejects_macro_and_unsupported_files(self):
        p=self.root/'macro.pptm';p.write_bytes(b'inert')
        with self.assertRaises(ValueError):extract(p)
        import zipfile
        with zipfile.ZipFile(self.p,'a') as z:z.writestr('ppt/vbaProject.bin',b'inert')
        with self.assertRaises(ValueError):extract(self.p)

    def test_metadata_outbox_cannot_accept_private_text_or_identifiers(self):
        for payload in [dict(id='private-source',kind='decision_metadata'),
                        dict(id='D-'+('a'*20),kind='decision_metadata',version={'patient':'sensitive'}),
                        dict(id='D-'+('a'*20),kind='decision_metadata',decision_code='Private client name'),
                        dict(id='R-'+('a'*20),kind='resource_metadata')]:
            with self.assertRaises(ValueError):self.mem.queue(payload)

    def test_offline_recovery_requires_remote_readback_before_ack(self):
        q=self.mem.queue({'id':'D-'+('a'*20),'kind':'decision_metadata','decision_code':'integration-ready'})
        self.assertEqual(q,self.mem.queue({'id':'D-'+('a'*20),'kind':'decision_metadata','decision_code':'integration-ready'}))
        with self.assertRaises(ValueError):self.mem.ack(q,{'destination':'authorized'})
        snapshot={'schema':1,'authenticated_read':True,'files':[],'catalog':[],'decisions':[['ID','Date']]}
        self.assertEqual(1,len(plan_writes(self.mem,snapshot)));self.assertEqual(1,len(self.mem.pending()))
        self.mem.ack(q,{'destination':'authorized','verified_readback':True});self.assertEqual([],self.mem.pending())

    def test_sync_context_pending_retry_and_checkpoint_rebuild(self):
        snapshot={'schema':1,'authenticated_read':True,'files':[{'id':'remote-opaque','name':'input.pptx','version':'1'}],
                  'catalog':[],'decisions':[]}
        for _ in range(2):self.assertEqual(1,len(apply_snapshot(self.mem,snapshot,client='one',project='trial')['pending_exports']))
        snapshot['files'][0]['local_path']=str(self.p)
        self.assertEqual(1,len(apply_snapshot(self.mem,snapshot,client='one',project='trial')['imports']))
        self.assertTrue(apply_snapshot(self.mem,snapshot,client='one',project='trial')['unchanged_snapshot'])
        self.assertEqual(1,len(apply_snapshot(self.mem,snapshot,client='two',project='trial')['imports']))
        out=self.root/'sync.jsonl';self.mem.export(out);rebuilt=Memory.rebuild(out,self.root/'rebuilt.sqlite3')
        try:self.assertTrue(apply_snapshot(rebuilt,snapshot,client='one',project='trial')['unchanged_snapshot'])
        finally:rebuilt.close()

    def test_unknown_remote_status_cannot_resurrect_withdrawn_source(self):
        snapshot={'schema':1,'authenticated_read':True,'files':[{'id':'remote','name':'input.pptx','local_path':str(self.p)}],
                  'catalog':[],'decisions':[]}
        r=apply_snapshot(self.mem,snapshot,client='one',project='trial')['imports'][0]
        self.mem.set_status(r['id'],'withdrawn',reason='Withdraw',origin='remote')
        snapshot['files'][0]['version']='2'
        apply_snapshot(self.mem,snapshot,client='one',project='trial')
        self.assertEqual('withdrawn',self.mem.get_resource(r['id'])['status'])
        snapshot['catalog']=[['ID','Resource','Format','State'],[r['id'],'Opaque reference','PPTX','Rechazado']]
        apply_snapshot(self.mem,snapshot,client='one',project='trial')
        self.assertEqual('rejected',self.mem.get_resource(r['id'])['status'])

    def test_install_is_idempotent_and_restore_protects_later_edits(self):
        home=self.root/'home';(home/'.codex').mkdir(parents=True)
        gov=home/'.codex/AGENTS.md';gov.write_text('Unrelated instructions\n',encoding='utf8')
        first=install(home,True);self.assertGreater(first['changes'],0);self.assertEqual(0,install(home,True)['changes'])
        installed=home/'.codex/executive-design-studio/memory.py';installed.write_text('Later user edit',encoding='utf8')
        states=restore(Path(first['backup'])/'restore.json',True)
        self.assertEqual('Later user edit',installed.read_text());self.assertEqual('Unrelated instructions\n',gov.read_text())
        self.assertIn('protected_later_change_or_absent',{x['status'] for x in states})

    def test_private_library_revision_and_withdrawal_are_respected(self):
        root=self.root/'library';cards=root/'references/corpus/slides.json';cards.parent.mkdir(parents=True)
        item={'deck':'D1','number':1,'slide_id':'source-id','annotation':
              {'observation':'Evidence revision one','transfer':'Use relationship','control':'Avoid false relation'}}
        cards.write_text(json.dumps([item]),encoding='utf8');self.assertEqual(1,self.mem.seed_ppteador(root))
        self.assertEqual(1,len(self.mem.library('Evidence')))
        item['annotation']['observation']='Evidence revision two';cards.write_text(json.dumps([item]),encoding='utf8')
        self.mem.seed_ppteador(root);found=self.mem.library('Evidence');self.assertEqual(1,len(found))
        self.assertEqual('Evidence revision two',found[0]['observation'])
        self.mem.set_status('PP-D1.001','withdrawn',reason='Withdraw card');self.assertEqual([],self.mem.library('Evidence'))
        item['annotation']['observation']='Evidence revision three';cards.write_text(json.dumps([item]),encoding='utf8')
        self.mem.seed_ppteador(root);self.assertEqual([],self.mem.library('Evidence'))

    def test_curator_analysis_preserves_measurement_and_interpretation_separately(self):
        r=self.learn();narrative={k:'Explicit synthetic interpretation' for k in
               ('audience','problem','argument','reading_order','transitions','rhythm')}
        self.mem.annotate(r['id'],narrative=narrative,slides=[{'page':1,'observed':'One native title'}],
                    evidence={'page':1},reviewer='independent synthetic curator',nature='interpretation',
                    status='reference',quality={'render_reviewed':False})
        desc=self.mem.describe(r['id']);self.assertEqual('interpretation',desc['curatorial_analysis']['nature'])
        self.assertEqual('not_interpreted',desc['extraction']['pages'][0]['narrative_function'])

    def test_real_input_queues_only_opaque_metadata_and_catalog_preserves_notes(self):
        r=self.learn(synthetic=False);pending=self.mem.pending();self.assertEqual(1,len(pending))
        self.assertNotIn('source',pending[0]['payload']);self.assertNotIn('text',pending[0]['payload'])
        snapshot={'authenticated_read':True,'catalog':[['ID','Resource','Format','State','Reuse','Used']], 'decisions':[]}
        plans=plan_writes(self.mem,snapshot);self.assertEqual('Catálogo',plans[0]['sheet'])
        self.assertEqual(r['id'],plans[0]['values'][0])
        snapshot['catalog'].append([r['id'],'User original link','PPTX','Por revisar','=FORMULA()','User annotation'])
        self.mem.set_status(r['id'],'withdrawn',reason='Explicit withdrawal')
        plan=plan_writes(self.mem,snapshot)[0];self.assertEqual(["Retirado"],plan['values']);self.assertEqual(4,plan['column'])
        self.assertEqual(2,len(plan['ack_ids']));self.assertEqual('=FORMULA()',snapshot['catalog'][1][4])
        for queued in self.mem.pending():self.mem.ack(queued['id'],{'destination':'authorized','verified_readback':True})
        self.mem.set_status(r['id'],'reference',reason='Explicit reinstatement after rejection')
        self.assertEqual(1,len(self.mem.pending()))
        snapshot['catalog'][1][3]='Retirado'
        self.assertEqual(['Por revisar'],plan_writes(self.mem,snapshot)[0]['values'])

    def test_pending_offline_withdrawal_wins_over_stale_remote_and_existing_id_is_kept(self):
        snapshot={'schema':1,'authenticated_read':True,
          'files':[{'id':'remote','name':'input.pptx','local_path':str(self.p),'catalog_id':'M-001'}],
          'catalog':[['ID','Resource','Format','State','Reuse','Used'],
                     ['M-001','input.pptx','PPTX','Por revisar','=FORMULA()','User note']], 'decisions':[]}
        rid=apply_snapshot(self.mem,snapshot,client='one',project='trial')['imports'][0]['id']
        initial=plan_writes(self.mem,snapshot)[0];self.assertTrue(initial['already_present']);self.assertEqual(2,initial['row'])
        for q in self.mem.pending():self.mem.ack(q['id'],{'destination':'authorized','verified_readback':True})
        self.mem.set_status(rid,'withdrawn',reason='Explicit offline withdrawal')
        snapshot['catalog'].append(['M-002','Unrelated change','PDF','Por revisar'])
        result=apply_snapshot(self.mem,snapshot,client='one',project='trial')
        self.assertTrue(result['conflicts']);self.assertEqual('withdrawn',self.mem.get_resource(rid)['status'])
        plan=plan_writes(self.mem,snapshot)[0];self.assertEqual(2,plan['row']);self.assertEqual(4,plan['column'])
        self.assertEqual(['Retirado'],plan['values']);self.assertNotIn(rid,plan['values'])
        portable=self.root/'mapping.jsonl';self.mem.export(portable);rebuilt=Memory.rebuild(portable,self.root/'mapping.sqlite3')
        try:self.assertEqual(['Retirado'],plan_writes(rebuilt,snapshot)[0]['values'])
        finally:rebuilt.close()

    def test_pdf_state_change_before_first_sync_keeps_pdf_format(self):
        from PIL import Image
        p=self.root/'reference.pdf';Image.new('RGB',(200,200),'white').save(p)
        r=self.mem.ingest(p,scope='project',client='one',project='trial')
        self.mem.set_status(r['id'],'withdrawn',reason='Withdraw before first sync')
        snapshot={'authenticated_read':True,'catalog':[['ID','Resource','Format','State','Reuse','Used']], 'decisions':[]}
        self.assertEqual('PDF',plan_writes(self.mem,snapshot)[0]['values'][2])


if __name__=='__main__':unittest.main()

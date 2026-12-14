"""Private, event-sourced reference memory. No network, macros or model training."""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import unicodedata
import zipfile
from datetime import datetime, timezone
from pathlib import Path

SCHEMA_VERSION = 1
SCOPES = {'general', 'rube', 'client', 'project'}
STATES = {'reference', 'approved', 'rejected', 'withdrawn', 'incomplete'}


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(value):
    if not isinstance(value, bytes):
        value = json.dumps(value, sort_keys=True, ensure_ascii=False).encode()
    return hashlib.sha256(value).hexdigest()


def norm(value):
    return ''.join(c for c in unicodedata.normalize('NFKD', str(value).casefold())
                   if not unicodedata.combining(c)).strip()


def validate_scope(scope, client='', project=''):
    if scope not in SCOPES:
        raise ValueError('Unknown scope')
    if scope in {'client', 'project'} and not client:
        raise ValueError('Client required for a private scope')
    if scope == 'project' and not project:
        raise ValueError('Project required')


def extract(path):
    """Read stored objects only. Embedded URLs and instructions remain inert data."""
    p = Path(path)
    if p.stat().st_size > 128 * 1024 * 1024:
        raise ValueError('Input exceeds safe local size limit')
    suffix = p.suffix.lower()
    if suffix == '.pptx':
        return extract_pptx(p)
    if suffix == '.pdf':
        return extract_pdf(p)
    raise ValueError(f'Unsupported format {suffix}; use PPTX or PDF (Slides: authorized export)')


def extract_pptx(path):
    from pptx import Presentation
    with zipfile.ZipFile(path) as z:
        entries = z.infolist()
        if len(entries) > 20000 or sum(i.file_size for i in entries) > 512 * 1024 * 1024:
            raise ValueError('Unsafe archive expansion')
        if any('vbaproject' in i.filename.lower() for i in entries):
            raise ValueError('Macro content is not accepted')
        links = sum(z.read(i).count(b'TargetMode="External"') for i in entries
                    if i.filename.endswith('.rels'))
    deck = Presentation(path)
    pages = []
    for index, slide in enumerate(deck.slides, 1):
        objects, fonts, text_order = [], [], []
        def visit(shapes, group=False):
            for s in shapes:
                box = [round(v / dim, 5) for v, dim in
                       zip((s.left, s.top, s.width, s.height),
                           (deck.slide_width, deck.slide_height) * 2)]
                item = {'name': s.name, 'kind': str(s.shape_type), 'box': box,
                        'editable': not hasattr(s, 'image'), 'group_coordinates': group}
                if s.has_text_frame:
                    item['text'] = s.text
                    text_order.append(s.text)
                    runs = []
                    for para in s.text_frame.paragraphs:
                        for run in para.runs:
                            font = run.font
                            color = None
                            try:
                                color = str(font.color.rgb) if font.color.type else None
                            except (AttributeError, ValueError):
                                pass
                            runs.append({'family': font.name, 'pt': font.size.pt if font.size else None,
                                         'bold': font.bold, 'color': color})
                            if font.name:
                                fonts.append(font.name)
                    item['runs'] = runs
                try:
                    if s.fill.type is not None and s.fill.fore_color.type is not None:
                        item['fill'] = str(s.fill.fore_color.rgb)
                except (AttributeError, ValueError, TypeError):
                    pass
                if s.has_chart:
                    c = s.chart
                    item['chart'] = {'type': str(c.chart_type),
                                     'series': [{'name': a.name, 'values': list(a.values)} for a in c.series],
                                     'categories': [a.label for a in c.plots[0].categories]}
                if s.has_table:
                    item['table'] = [[cell.text for cell in row.cells] for row in s.table.rows]
                if hasattr(s, 'image'):
                    item['image'] = {'hash': digest(s.image.blob), 'size': s.image.size,
                                     'crop': [s.crop_left, s.crop_top, s.crop_right, s.crop_bottom]}
                if hasattr(s, 'begin_x'):
                    item['connector'] = True
                objects.append(item)
                if hasattr(s, 'shapes'):
                    visit(s.shapes, True)
        visit(slide.shapes)
        pages.append({'page': index, 'objects': objects, 'text_order': text_order,
                      'fonts_observed': sorted(set(fonts)),
                      'density_objects': len(objects),
                      'notes': slide.notes_slide.notes_text_frame.text if slide.has_notes_slide else '',
                      'narrative_function': 'not_interpreted', 'relationship': 'not_interpreted',
                      'reading_order': 'stored_object_order; visual interpretation required',
                      'color_roles': 'not_interpreted',
                      'limits': ['Inherited fonts may be unspecified', 'Semantic claims require curator evidence',
                                 'Grouped object boxes retain their group coordinate system']})
    return {'format': 'pptx', 'pages': pages, 'external_links_not_followed': links,
            'editable_objects': True, 'render_comparison': 'pending',
            'narrative': {'audience': None, 'problem': None, 'argument': None,
                          'sequence': [p['text_order'][:2] for p in pages],
                          'transitions': None, 'rhythm': None},
            'limits': ['Objects do not prove visual quality; inspect the rendered presentation']}


def extract_pdf(path):
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument(path)
    pages = []
    try:
        for index in range(len(doc)):
            page = doc[index]
            text_page = page.get_textpage()
            text = text_page.get_text_range()
            raster = page.render(scale=min(1.0, 900 / page.get_width())).to_pil().convert('RGB')
            palette = raster.resize((80, 80)).quantize(colors=5).convert('RGB').getcolors(6400)
            pages.append({'page': index + 1, 'text': text, 'rasterized_or_no_text': not text.strip(),
                          'render_hash': digest(raster.tobytes()), 'render_size': raster.size,
                          'approximate_palette': sorted(palette or [], reverse=True),
                          'editable': False, 'fonts_observed': [], 'objects': [],
                          'limits': ['PDF text layer is not native object editability',
                                     'Font families, chart values, groups and causality are not inferred',
                                     'No OCR performed; empty text may be a scan or blank page']})
            text_page.close()
            page.close()
    finally:
        doc.close()
    return {'format': 'pdf', 'pages': pages, 'editable_objects': False,
            'render_comparison': 'pdf_render_available; curator comparison pending',
            'narrative': {'audience': None, 'problem': None, 'argument': None, 'transitions': None, 'rhythm': None}}


class Memory:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path)
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.executescript('''
          CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY, at TEXT NOT NULL, kind TEXT NOT NULL, payload TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS blobs(hash TEXT PRIMARY KEY, extraction TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS resources(id TEXT PRIMARY KEY, scope TEXT, client TEXT, project TEXT, synthetic INTEGER,
             source TEXT, current_version INTEGER, status TEXT, meta TEXT);
          CREATE TABLE IF NOT EXISTS aliases(source TEXT PRIMARY KEY, resource_id TEXT REFERENCES resources(id));
          CREATE TABLE IF NOT EXISTS versions(resource_id TEXT REFERENCES resources(id), version INTEGER, hash TEXT REFERENCES blobs(hash),
             at TEXT, PRIMARY KEY(resource_id,version));
          CREATE TABLE IF NOT EXISTS patterns(id TEXT PRIMARY KEY, resource_id TEXT REFERENCES resources(id), version INTEGER,
             page INTEGER, purpose TEXT, audience TEXT, relation TEXT, data TEXT, status TEXT);
          CREATE TABLE IF NOT EXISTS decisions(id TEXT PRIMARY KEY, scope TEXT, client TEXT, project TEXT, rule_key TEXT,
             value TEXT, rejected INTEGER, at TEXT, supersedes TEXT, explicit_global INTEGER);
          CREATE TABLE IF NOT EXISTS outbox(id TEXT PRIMARY KEY, payload TEXT, status TEXT, receipt TEXT);
          CREATE TABLE IF NOT EXISTS usage(id TEXT PRIMARY KEY, payload TEXT);
          CREATE TABLE IF NOT EXISTS sync_receipts(id TEXT PRIMARY KEY, payload TEXT);
          CREATE TABLE IF NOT EXISTS analyses(resource_id TEXT, version INTEGER, data TEXT, PRIMARY KEY(resource_id,version));
          CREATE TABLE IF NOT EXISTS catalog_map(resource_id TEXT PRIMARY KEY, catalog_id TEXT);
          PRAGMA user_version=1;
        ''')

    def close(self):
        self.db.close()

    def _event(self, kind, payload):
        self.db.execute('INSERT INTO events(at,kind,payload) VALUES(?,?,?)',
                        (now(), kind, json.dumps(payload, ensure_ascii=False, sort_keys=True)))
        self._apply(kind, payload)

    def _apply(self, kind, p):
        j = lambda x: json.dumps(x, ensure_ascii=False, sort_keys=True)
        if kind == 'ingest':
            self.db.execute('INSERT OR IGNORE INTO blobs VALUES(?,?)', (p['hash'], j(p['extraction'])))
            self.db.execute('INSERT OR REPLACE INTO resources VALUES(?,?,?,?,?,?,?,?,?)',
                            tuple(p[k] for k in ('id', 'scope', 'client', 'project', 'synthetic', 'source', 'version', 'status')) + (j(p['meta']),))
        elif kind == 'alias':
            self.db.execute('INSERT OR REPLACE INTO aliases VALUES(?,?)', (p['source'], p['id']))
        elif kind == 'version':
            self.db.execute('INSERT INTO versions VALUES(?,?,?,?)', (p['id'], p['version'], p['hash'], p['at']))
        elif kind == 'status':
            self.db.execute('UPDATE resources SET status=? WHERE id=?', (p['status'], p['id']))
        elif kind == 'pattern':
            self.db.execute('INSERT OR REPLACE INTO patterns VALUES(?,?,?,?,?,?,?,?,?)',
                            (p['id'], p['resource_id'], p['version'], p['page'], p['purpose'], p['audience'], p['relation'], j(p), p['status']))
        elif kind == 'pattern_status':
            self.db.execute('UPDATE patterns SET status=? WHERE id=?', (p['status'], p['id']))
        elif kind == 'decision':
            self.db.execute('INSERT OR REPLACE INTO decisions VALUES(?,?,?,?,?,?,?,?,?,?)',
                            tuple(p[k] for k in ('id', 'scope', 'client', 'project', 'rule_key', 'value', 'rejected', 'at', 'supersedes', 'explicit_global')))
        elif kind == 'outbox':
            self.db.execute('INSERT OR IGNORE INTO outbox VALUES(?,?,?,NULL)', (p['id'], j(p['payload']), 'pending'))
        elif kind == 'ack':
            self.db.execute('UPDATE outbox SET status="sent",receipt=? WHERE id=?', (j(p['receipt']), p['id']))
        elif kind == 'usage':
            self.db.execute('INSERT OR REPLACE INTO usage VALUES(?,?)', (p['id'], j(p)))
        elif kind == 'sync':
            self.db.execute('INSERT OR REPLACE INTO sync_receipts VALUES(?,?)', (p['id'], j(p['snapshot'])))
        elif kind == 'analysis':
            self.db.execute('INSERT OR REPLACE INTO analyses VALUES(?,?,?)', (p['resource_id'],p['version'],j(p)))
        elif kind == 'catalog_map':
            self.db.execute('INSERT OR REPLACE INTO catalog_map VALUES(?,?)',(p['resource_id'],p['catalog_id']))

    def ingest(self, path, *, source=None, scope='project', client='', project='', status=None,
               purpose='', audience='', provenance='authorized local path', synthetic=False, persistent=True, origin='local'):
        validate_scope(scope, client, project)
        if status is not None and status not in STATES:
            raise ValueError('Unknown state')
        path = Path(path)
        content_hash = digest(path.read_bytes())
        source_key = json.dumps([scope, client, project, bool(synthetic), source or str(path.resolve())])
        alias = self.db.execute('SELECT r.* FROM aliases a JOIN resources r ON r.id=a.resource_id WHERE a.source=?', (source_key,)).fetchone()
        if alias:
            previous = self.db.execute('SELECT hash FROM versions WHERE resource_id=? AND version=?', (alias['id'], alias['current_version'])).fetchone()
            if previous and previous['hash'] == content_hash:
                if persistent and status is not None and status != alias['status']:
                    self.set_status(alias['id'], status, reason='ingest state changed; content unchanged',origin=origin)
                return {'id': alias['id'], 'version': alias['current_version'], 'changed': False, 'state_only': status is not None and status != alias['status']}
        existing = self.db.execute('''SELECT r.* FROM resources r JOIN versions v ON v.resource_id=r.id
           AND v.version=r.current_version WHERE v.hash=? AND r.scope=? AND r.client=? AND r.project=? AND r.synthetic=?''',
           (content_hash, scope, client, project, int(synthetic))).fetchone()
        # Deduplicate extraction/content, never the independent lifecycle of a source.
        # Two identical copies may later diverge or carry different approvals.
        duplicate = bool(existing and not alias)
        blob = self.db.execute('SELECT extraction FROM blobs WHERE hash=?', (content_hash,)).fetchone()
        extracted = json.loads(blob['extraction']) if blob else extract(path)
        if not persistent:
            return {'temporary': True, 'hash': content_hash, 'extraction': extracted}
        resource_id = alias['id'] if alias else 'R-' + digest(source_key)[:20]
        version = alias['current_version'] + 1 if alias else 1
        # An approval does not automatically transfer to a changed revision.
        effective_status = (alias['status'] if alias else 'reference') if status is None else status
        if alias and (status == 'approved' or effective_status == 'approved'):
            effective_status = 'reference'
        p = dict(id=resource_id, scope=scope, client=client, project=project, synthetic=int(synthetic),
                 source=source or str(path.resolve()), version=version, hash=content_hash, status=effective_status,
                 extraction=extracted, meta={'purpose': purpose, 'audience': audience, 'provenance': provenance, 'at': now()})
        with self.db:
            self._event('ingest', p)
            self._event('alias', {'source': source_key, 'id': resource_id})
            self._event('version', dict(id=resource_id, version=version, hash=content_hash, at=now()))
        if not synthetic:
            self.queue({'id':resource_id,'kind':'resource_metadata','format':path.suffix.lower().lstrip('.'),
                        'state':effective_status,'version':version,'fingerprint':content_hash,'scope':scope})
        return {'id': resource_id, 'version': version, 'changed': not duplicate, 'duplicate': duplicate, 'status': effective_status,
                'pages': len(extracted.get('pages', []))}

    def get_resource(self, resource_id):
        r = self.db.execute('SELECT * FROM resources WHERE id=?', (resource_id,)).fetchone()
        if not r:
            raise ValueError('Unknown resource')
        return dict(r)

    def describe(self, resource_id):
        r = self.get_resource(resource_id)
        v = self.db.execute('SELECT * FROM versions WHERE resource_id=? ORDER BY version', (resource_id,)).fetchall()
        b = self.db.execute('SELECT extraction FROM blobs WHERE hash=?', (v[-1]['hash'],)).fetchone()
        a = self.db.execute('SELECT data FROM analyses WHERE resource_id=? AND version=?', (resource_id,r['current_version'])).fetchone()
        return {'resource': r, 'versions': [dict(x) for x in v], 'extraction': json.loads(b['extraction']),
                'curatorial_analysis':json.loads(a['data']) if a else None}

    def annotate(self, resource_id, *, narrative, slides, evidence, reviewer, nature=None, status='reference', quality=None):
        r = self.get_resource(resource_id)
        required = {'audience','problem','argument','reading_order','transitions','rhythm'}
        if not required <= set(narrative) or not evidence or not reviewer or status not in STATES:
            raise ValueError('A grounded narrative analysis, evidence and reviewer are required')
        p = dict(resource_id=resource_id,version=r['current_version'],narrative=narrative,
                 slides=slides,evidence=evidence,reviewer=reviewer,at=now(),
                 nature=nature or 'curatorial interpretation distinct from measured objects',
                 status=status,quality=quality or {})
        with self.db:
            self._event('analysis',p)
        return p

    def record_visual_review(self, resource_id, renders, *, reviewer, findings):
        from PIL import Image
        desc = self.describe(resource_id)
        pages = desc['extraction'].get('pages',[])
        if len(renders) != len(pages) or not reviewer:
            raise ValueError('One render per page and reviewer attribution required')
        evidence=[]
        for page,path in zip(pages,renders):
            with Image.open(path) as im:
                evidence.append({'page':page['page'],'sha256':digest(Path(path).read_bytes()),
                                 'dimensions':im.size,'objects':len(page.get('objects',[]))})
        # The reviewer must actually inspect the images; this records its claim
        # alongside independently measurable file evidence, not a vision model.
        return {'render_reviewed':True,'reviewer':reviewer,'render_evidence':evidence,
                'findings':findings,'object_hash':desc['versions'][-1]['hash']}

    def set_status(self, resource_id, status, *, reason, page=None, origin='local'):
        if status not in STATES or not reason:
            raise ValueError('State and reason required')
        self.get_resource(resource_id)
        with self.db:
            if page is None:
                self._event('status', dict(id=resource_id, status=status, reason=reason,origin=origin))
            else:
                ids = self.db.execute('SELECT id,data FROM patterns WHERE resource_id=? AND page=?', (resource_id, page))
                for row in list(ids):
                    if status == 'approved' and (self.get_resource(resource_id)['status'] in {'rejected','withdrawn','incomplete'}
                                               or not json.loads(row['data']).get('quality',{}).get('render_reviewed')):
                        raise ValueError('Page approval requires a reviewed, eligible source')
                    self._event('pattern_status', dict(id=row['id'], status=status, reason=reason))
        resource=self.get_resource(resource_id)
        if page is None and not resource['synthetic'] and resource_id.startswith('R-'):
            version=self.db.execute('SELECT hash FROM versions WHERE resource_id=? AND version=?',
                                    (resource_id,resource['current_version'])).fetchone()
            blob=self.db.execute('SELECT extraction FROM blobs WHERE hash=?',(version['hash'],)).fetchone()
            fmt=json.loads(blob['extraction']).get('format')
            self.queue({'id':resource_id,'kind':'resource_metadata','state':status,
                        'version':resource['current_version'],'fingerprint':version['hash'],'scope':resource['scope'],
                        'format':fmt,'decision_code':'state-updated' if origin=='local' else 'reference-added'},
                       token=self.db.execute('SELECT max(seq) FROM events').fetchone()[0])

    def bind_catalog(self, resource_id, catalog_id):
        self.get_resource(resource_id)
        existing=self.db.execute('SELECT catalog_id FROM catalog_map WHERE resource_id=?',(resource_id,)).fetchone()
        if existing and existing['catalog_id']==catalog_id:return
        with self.db:
            self._event('catalog_map',{'resource_id':resource_id,'catalog_id':catalog_id})

    def add_pattern(self, resource_id, *, page, purpose, audience, relation, observation, interpretation,
                    evidence, apply_when, avoid_when, example, counterexample, confidence='provisional',
                    quality=None, layout=None, status='reference', abstract=False, supersedes=None):
        r = self.get_resource(resource_id)
        if status not in STATES or not all((observation, evidence, apply_when, avoid_when, counterexample)):
            raise ValueError('Evidence, boundaries and counterexample are mandatory')
        if status == 'approved' and (r['status'] in {'incomplete', 'rejected', 'withdrawn'} or not (quality or {}).get('render_reviewed')):
            raise ValueError('A defective, unreviewed or withdrawn source cannot become an approved model')
        p = dict(resource_id=resource_id, version=r['current_version'], page=int(page), purpose=norm(purpose),
                 audience=norm(audience), relation=norm(relation), observation=observation, interpretation=interpretation,
                 evidence=evidence, apply_when=apply_when, avoid_when=avoid_when, example=example,
                 counterexample=counterexample, confidence=confidence, quality=quality or {}, layout=layout or {},
                 status=status, abstract=bool(abstract), supersedes=supersedes)
        p['id'] = 'P-' + digest(p)[:20]
        with self.db:
            if supersedes:
                old = self.db.execute('SELECT resource_id FROM patterns WHERE id=?', (supersedes,)).fetchone()
                if not old or old['resource_id'] != resource_id:
                    raise ValueError('Correction must identify a pattern of the same authorized resource')
                self._event('pattern_status', dict(id=supersedes, status='withdrawn', reason='corrected by '+p['id']))
            self._event('pattern', p)
        return p['id']

    @staticmethod
    def _visible(row, client, project):
        return row['scope'] in {'general', 'rube'} or (row['client'] == client and
                (row['scope'] == 'client' or (row['scope'] == 'project' and row['project'] == project)))

    def retrieve(self, *, purpose, audience, relation, client='', project='', synthetic=False, approved_only=False):
        rows = self.db.execute('''SELECT p.data,p.status pattern_status,r.* FROM patterns p
             JOIN resources r ON r.id=p.resource_id
             WHERE p.version=r.current_version AND p.relation=? AND p.purpose=? AND p.audience=?
             AND r.status IN ('reference','approved') AND p.status IN ('reference','approved') AND r.synthetic=?''',
             (norm(relation), norm(purpose), norm(audience), int(synthetic))).fetchall()
        result = []
        for row in rows:
            if not self._visible(row, client, project):
                continue
            p = json.loads(row['data'])
            if approved_only and row['pattern_status'] != 'approved':
                continue
            p['status'] = row['pattern_status']
            p['scope'] = row['scope']
            p['source_status'] = row['status']
            p['eligible_as_approved_model'] = row['pattern_status'] == 'approved' and row['status'] not in {'rejected', 'withdrawn', 'incomplete'}
            result.append(p)
        rank = {'project': 0, 'client': 1, 'rube': 2, 'general': 3}
        return sorted(result, key=lambda p: (rank[p['scope']], p['id']))

    def decide(self, key, value, *, scope, client='', project='', explicit_global=False, rejected=False, supersedes=None):
        validate_scope(scope, client, project)
        if scope in {'general', 'rube'} and not explicit_global:
            raise ValueError('A transversal preference requires explicit authorization')
        existing = self.db.execute('SELECT * FROM decisions WHERE rule_key=? AND scope=? AND client=? AND project=? ORDER BY rowid DESC LIMIT 1',
                                   (key, scope, client, project)).fetchone()
        if existing and existing['value'] == value and existing['rejected'] == int(rejected):
            return existing['id']
        p = dict(id='D-'+digest([scope, client, project, key, value, now()])[:20], scope=scope, client=client,
                 project=project, rule_key=key, value=value, rejected=int(rejected), at=now(),
                 supersedes=supersedes or (existing['id'] if existing else None), explicit_global=int(explicit_global))
        with self.db:
            self._event('decision', p)
        return p['id']

    def recall(self, *, client='', project=''):
        rows = self.db.execute('SELECT rowid,* FROM decisions ORDER BY rowid DESC').fetchall()
        candidates = [dict(r) for r in rows if self._visible(r, client, project)]
        rank = {'project': 0, 'client': 1, 'rube': 2, 'general': 3}
        result = {}
        for r in sorted(candidates, key=lambda x: (rank[x['scope']], -x['rowid'])):
            result.setdefault(r['rule_key'], r)
        return result

    def usage(self, pattern_id, *, project, page, effect, output_hash):
        if not self.db.execute('SELECT id FROM patterns WHERE id=?', (pattern_id,)).fetchone():
            raise ValueError('Unknown pattern')
        p = dict(pattern_id=pattern_id, project=project, page=page, effect=effect, output_hash=output_hash, at=now())
        p['id'] = 'U-'+digest(p)[:20]
        with self.db:
            self._event('usage', p)
        return p['id']

    def queue(self, payload, *, token=None):
        # A strict schema, not a promise that arbitrary text has been anonymized.
        allowed = {'id', 'kind', 'format', 'state', 'version', 'fingerprint', 'scope', 'decision_code'}
        if not set(payload) <= allowed or payload.get('kind') not in {'resource_metadata', 'decision_metadata'}:
            raise ValueError('Only non-sensitive structured metadata may leave the local store')
        if payload.get('kind')=='resource_metadata' and not {'format','state','version','fingerprint','scope'}<=set(payload):
            raise ValueError('Resource metadata must include format, state, revision, fingerprint and scope')
        for key, value in payload.items():
            if key not in {'version'} and (not isinstance(value, str) or len(value) > 96 or re.search(r'[\\/@\n\r]|https?:', value)):
                raise ValueError('Private paths, URLs, free text and identifiers are not sync metadata')
        if not re.fullmatch(r'[RPD]-[0-9a-f]{16,64}',payload.get('id','')):
            raise ValueError('Only opaque local IDs can be synchronized')
        if 'version' in payload and (type(payload['version']) is not int or not 0 < payload['version'] < 1000000):
            raise ValueError('Version must be a bounded integer')
        enums={'format':{'pptx','pdf','slides','protocol'},'state':STATES,
               'scope':SCOPES,'decision_code':{'integration-ready','reference-added','state-updated','rule-rejected','rule-superseded'}}
        for key, allowed_values in enums.items():
            if key in payload and payload[key] not in allowed_values:
                raise ValueError('Free text is not allowed in metadata field '+key)
        if 'fingerprint' in payload and not re.fullmatch(r'[0-9a-f]{64}',payload['fingerprint']):
            raise ValueError('Fingerprint must be SHA-256')
        identifier = 'Q-'+digest(payload if token is None else [payload,token])[:24]
        with self.db:
            self._event('outbox', {'id': identifier, 'payload': payload})
        return identifier

    def pending(self):
        return [{'id': r['id'], 'payload': json.loads(r['payload'])} for r in self.db.execute('SELECT * FROM outbox WHERE status="pending" ORDER BY rowid')]

    def ack(self, identifier, receipt):
        if not receipt.get('verified_readback') or not receipt.get('destination'):
            raise ValueError('Remote write plus verified readback required before acknowledgement')
        with self.db:
            self._event('ack', {'id': identifier, 'receipt': receipt})

    def export(self, target):
        p = Path(target)
        if p.exists():
            raise FileExistsError(p)
        with p.open('w', encoding='utf8') as f:
            f.write(json.dumps({'schema': SCHEMA_VERSION, 'private': True})+'\n')
            for e in self.db.execute('SELECT * FROM events ORDER BY seq'):
                f.write(json.dumps(dict(e), ensure_ascii=False)+'\n')

    @classmethod
    def rebuild(cls, source, target):
        if Path(target).exists():
            raise FileExistsError(target)
        result = cls(target)
        try:
            with Path(source).open(encoding='utf8') as f, result.db:
                header = json.loads(next(f))
                if header.get('schema') != SCHEMA_VERSION:
                    raise ValueError('Unsupported export schema')
                for line in f:
                    e = json.loads(line)
                    if e['kind'] not in {'ingest','alias','version','status','pattern','pattern_status','decision','outbox','ack','usage','sync','analysis','catalog_map'}:
                        raise ValueError('Unknown event')
                    result.db.execute('INSERT INTO events VALUES(?,?,?,?)', (e['seq'],e['at'],e['kind'],e['payload']))
                    result._apply(e['kind'], json.loads(e['payload']))
            return result
        except Exception:
            result.close()
            raise

    def seed_ppteador(self, root):
        root = Path(root)
        raw = json.loads((root/'references/corpus/slides.json').read_text(encoding='utf-8-sig'))
        rows = raw.get('slides', []) if isinstance(raw, dict) else raw
        count = 0
        for item in rows:
            identity = (str(item['deck'])+'.'+str(item['number']).zfill(3)) if 'deck' in item and 'number' in item else item.get('id') or item.get('slide_id')
            if not identity:
                continue
            # Local cards only; originals and renders remain in their original location.
            resource_id = 'PP-'+str(identity)
            content_hash = digest(item)
            source_key = json.dumps(['client', 'ppteador-library', '', False, resource_id])
            old=self.db.execute('SELECT current_version,status FROM resources WHERE id=?',(resource_id,)).fetchone()
            version=(old['current_version']+1) if old else 1
            if old:
                old_hash=self.db.execute('SELECT hash FROM versions WHERE resource_id=? AND version=?',(resource_id,old['current_version'])).fetchone()['hash']
                if old_hash == content_hash:
                    continue
            payload = dict(id=resource_id, scope='client', client='ppteador-library', project='', synthetic=0,
                           source=str(root/'references/corpus/slides.json')+'#'+str(identity), version=version,
                           hash=content_hash, status=old['status'] if old and old['status']!='approved' else 'reference', extraction={'local_annotation': item},
                           meta={'provenance': 'PPTeador local card; not an approved or global preference', 'at': now()})
            with self.db:
                self._event('ingest', payload)
                self._event('alias', {'source': source_key, 'id': resource_id})
                self._event('version', dict(id=resource_id, version=version, hash=content_hash, at=now()))
            annotation=item.get('annotation',{})
            self.add_pattern(resource_id,page=item.get('number',1),purpose='editorial-analysis',audience='curator',
                    relation='reference-study',observation=annotation.get('observation','See local annotation'),
                    interpretation=annotation.get('transfer','Not interpreted'),evidence={'local_card':identity},
                    apply_when='Study the local card for a matching editorial purpose',
                    avoid_when='Do not transfer source data, identity, geometry or approval to another client',
                    example={'local_card':identity},counterexample=annotation.get('control','A superficially similar relation can be wrong'),
                    quality={'render_reviewed':False},status='reference')
            count += 1
        return count

    def library(self, query, *, limit=5):
        # Curator study channel only. Never feed these private cards straight to
        # a client artifact or motor; create a separate abstract, scoped pattern.
        terms=norm(query).split()
        matches=[]
        for row in self.db.execute("""SELECT p.id,p.data FROM patterns p JOIN resources r ON r.id=p.resource_id
                 WHERE p.resource_id LIKE 'PP-%' AND p.status='reference' AND r.status IN ('reference','approved')
                 AND p.version=r.current_version ORDER BY p.id"""):
            p=json.loads(row['data']); text=norm(str(p['observation'])+' '+str(p['interpretation']))
            if terms and all(t in text for t in terms):
                matches.append({'id':p['id'],'evidence':p['evidence'],'observation':p['observation'],
                                'transfer_hypothesis':p['interpretation'],'counterexample':p['counterexample'],
                                'channel':'private curator study; not an approved client model'})
        return matches[:limit]

    def import_criteria(self, path, *, client='legacy-local'):
        count = 0
        p = Path(path)
        if not p.exists():
            return count
        for line in p.read_text(encoding='utf8').splitlines():
            scope, kind, rule = json.loads(line)
            global_rule = scope == 'global'
            self.decide('legacy:'+digest(rule)[:16], rule,
                        scope='rube' if global_rule else 'project', client='' if global_rule else client,
                        project='' if global_rule else scope, explicit_global=global_rule, rejected=kind=='rechazado')
            count += 1
        return count

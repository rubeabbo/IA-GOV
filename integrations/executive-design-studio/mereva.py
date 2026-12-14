"""Connector snapshot bridge. The coordinating agent performs authenticated I/O.

This module has no credentials, remote IDs or HTTP client. It never follows URLs.
"""
import json
from pathlib import Path
from memory import digest, norm, now

STATE_MAP = {'por revisar': 'reference', 'referencia': 'reference', 'reference': 'reference',
             'aprobado': 'approved', 'modelo aprobado': 'approved', 'approved': 'approved',
             'rechazado': 'rejected', 'descartado': 'rejected', 'rejected': 'rejected',
             'retirado': 'withdrawn', 'withdrawn': 'withdrawn', 'incompleto': 'incomplete'}


def cells_to_rows(sheet):
    rows = []
    for grid in sheet.get('data', []):
        for row in grid.get('rowData', []):
            rows.append([v.get('formattedValue', v.get('userEnteredValue', {}).get('stringValue', ''))
                         for v in row.get('values', [])])
    return rows


def apply_snapshot(memory, snapshot, *, client, project):
    """Apply a connector-read snapshot, separating state changes from extraction.

    Missing local exports are returned for the agent to materialize through its
    authorized connector. A remote id is never interpreted as a local filename.
    """
    if snapshot.get('schema') != 1 or not snapshot.get('authenticated_read'):
        raise ValueError('A versioned, authenticated connector snapshot is required')
    if not client or not project:
        raise ValueError('Synchronization requires explicit privacy context')
    semantic_snapshot = {k:v for k,v in snapshot.items() if k not in {'observed_at','at'}}
    key = digest([client, project, semantic_snapshot])
    if memory.db.execute('SELECT id FROM sync_receipts WHERE id=?', (key,)).fetchone():
        return {'unchanged_snapshot': True, 'imports': [], 'pending_exports': [], 'errors': []}
    result = {'imports': [], 'pending_exports': [], 'state_changes': [], 'errors': [],'conflicts':[]}
    catalog = snapshot.get('catalog', [])
    states = {}
    for row in catalog[1:]:
        if len(row) >= 4:
            state=STATE_MAP.get(norm(row[3]))
            if state:
                states[row[1]] = state
                states[row[0]] = state
    for item in snapshot.get('files', []):
        try:
            source = 'drive:'+item['id']
            state = states.get(item.get('catalog_id'), states.get(item.get('name')))
            local = item.get('local_path')
            source_key = json.dumps(['project', client, project, False, source])
            alias = memory.db.execute('SELECT resource_id FROM aliases WHERE source=?', (source_key,)).fetchone()
            if state is None and alias:
                state=states.get(alias['resource_id'])
            catalog_id=item.get('catalog_id')
            if catalog_id and not any(row and row[0]==catalog_id for row in catalog[1:]):
                raise ValueError('Catalog mapping must identify an existing, read row')
            if not catalog_id:
                catalog_id=next((row[0] for row in catalog[1:] if len(row)>1 and row[1]==item.get('name')),None)
            if alias:
                if catalog_id:memory.bind_catalog(alias['resource_id'],catalog_id)
                else:
                    mapping=memory.db.execute('SELECT catalog_id FROM catalog_map WHERE resource_id=?',(alias['resource_id'],)).fetchone()
                    if mapping:state=states.get(mapping['catalog_id'],state)
                pending=[q for q in memory.pending() if q['payload'].get('id')==alias['resource_id']
                         and q['payload'].get('decision_code')=='state-updated']
                if pending and state is not None and pending[-1]['payload']['state']!=state:
                    result['conflicts'].append({'resource_id':alias['resource_id'],'local_state':pending[-1]['payload']['state'],
                                               'remote_state':state,'action':'preserve pending local decision; coordinator resolves causality'})
                    state=None
            if not local:
                if alias and state is not None and state != memory.get_resource(alias['resource_id'])['status']:
                    memory.set_status(alias['resource_id'], state, reason='MEREVA catalog state snapshot',origin='remote')
                    result['state_changes'].append(alias['resource_id'])
                # Metadata unchanged can skip export; content hashes/version are recorded in checkpoint.
                previous = memory.db.execute('SELECT payload FROM sync_receipts ORDER BY rowid DESC').fetchall()
                identical = any(any(f.get('id') == item['id'] and
                                    f.get('version') == item.get('version') and
                                    f.get('modified_time') == item.get('modified_time') and
                                    f.get('checksum') == item.get('checksum')
                                    for f in json.loads(p['payload']).get('files', [])) for p in previous
                                    if json.loads(p['payload']).get('_context') == [client,project])
                if not alias or not identical:
                    result['pending_exports'].append(item)
                continue
            imported=memory.ingest(local, source=source, scope='project', client=client,
                                                   project=project, status=state,
                                                   provenance='MEREVA authenticated export',
                                                   purpose=item.get('purpose', ''), audience=item.get('audience', ''),origin='remote')
            if catalog_id:memory.bind_catalog(imported['id'],catalog_id)
            result['imports'].append(imported)
        except Exception as exc:
            result['errors'].append({'id': item.get('id'), 'error': str(exc)})
    for row in snapshot.get('decisions', [])[1:]:
        if len(row) < 4 or norm(row[0]) in {'por recurso', 'id o alcance'}:
            continue
        # A spreadsheet label is not evidence of transversal authorization.
        # Imported decisions remain confined to this project by default.
        decision_key = 'mereva:'+digest(row[0])[:20]
        memory.decide(decision_key, row[3], scope='project', client=client, project=project,
                      rejected=norm(row[2]) in {'rechazado', 'descartado'})
    # Do not acknowledge unfinished imports. A retry must still see pending work.
    if not result['pending_exports'] and not result['errors'] and not result['conflicts']:
        with memory.db:
            memory._event('sync', {'id':key, 'snapshot':{**snapshot, '_context':[client,project]}})
    result['snapshot_id'] = key
    result['at'] = now()
    return result


def plan_writes(memory, snapshot):
    """Plan additive technical metadata in empty cells, preserving columns/notes.

    The agent must reread exact cells and apply via a connector, then read back
    and acknowledge. Formulas or notes anywhere in the target row block it.
    """
    if not snapshot.get('authenticated_read'):
        raise ValueError('Read before write')
    existing = {str(r[0]) for r in snapshot.get('decisions', []) if r}
    catalog_rows={str(row[0]):index+1 for index,row in enumerate(snapshot.get('catalog',[])) if row}
    plans = []
    base_row = len(snapshot.get('decisions', [])) + 1
    catalog_next=len(snapshot.get('catalog',[]))+1
    # Only the latest pending state of a resource is useful remotely; retaining
    # each queued event locally still preserves full history and retry identity.
    queued_rows=memory.pending()
    resource_latest={}
    for item in queued_rows:
        if item['payload']['kind']=='resource_metadata':
            resource_latest[item['payload']['id']]=item
    for resource_id,item in sorted(resource_latest.items()):
        payload=item['payload']
        mapping=memory.db.execute('SELECT catalog_id FROM catalog_map WHERE resource_id=?',(resource_id,)).fetchone()
        catalog_id=mapping['catalog_id'] if mapping else resource_id
        row_number=catalog_rows.get(catalog_id)
        state={'reference':'Por revisar','approved':'Aprobado','rejected':'Rechazado','withdrawn':'Retirado','incomplete':'Incompleto'}[payload['state']]
        ack_ids=[x['id'] for x in queued_rows if x['payload']['kind']=='resource_metadata' and x['payload']['id']==resource_id]
        if row_number:
            old=snapshot['catalog'][row_number-1]
            if len(old)>3 and norm(old[3])==norm(state):
                plans.append({'id':item['id'],'ack_ids':ack_ids,'sheet':'Catálogo','row':row_number,
                              'already_present':True,'requires_readback':True})
            else:
                # Update state only. Preserve the original resource, formulas,
                # annotations and the user's reuse/use-history columns.
                plans.append({'id':item['id'],'ack_ids':ack_ids,'sheet':'Catálogo','row':row_number,'column':4,
                              'values':[state],'requires_cell_read':True,'requires_readback':True})
        else:
            plans.append({'id':item['id'],'ack_ids':ack_ids,'sheet':'Catálogo','row':catalog_next,
                          'values':[resource_id,'Referencia '+resource_id,payload.get('format','PPTX').upper(),state,'',''],
                          'requires_empty_cell_read':True,'requires_readback':True})
            catalog_next+=1
    for queued in queued_rows:
        payload = queued['payload']
        if queued['id'] in existing:
            plans.append({'id': queued['id'], 'already_present': True, 'requires_readback': True})
            continue
        if payload['kind'] != 'decision_metadata':
            continue
        row = [queued['id'], now()[:10], payload.get('decision_code', 'runtime-metadata'),
               'EDS contract 1.0.0', 'Technical metadata only', 'Local verification completed']
        plans.append({'id': queued['id'], 'sheet': 'Decisiones', 'row': base_row,
                      'values': row, 'requires_empty_cell_read': True, 'requires_readback': True})
        base_row += 1
    return plans

"""Generate V015 for the persistent local cluster. Only static identifiers enter SQL.
An object is a typed row, [] is an ordered child table, {} is a keyed child table.
"""
from pathlib import Path

def fields(names):
    return {name:'text' for name in names.split()}

def keyed(value):
    return {'*':value}

text='text'
date='date'
schemas={
    'market':dict(country=text,zone=text,first=date,last=date,warehouses=[text],channels=[text],
                  permits=[dict(sku=text,channel=text,start=date,end=date,allow='boolean')]),
    'channel':dict(upstream=text,transaction_types=[text],leaves=keyed(('label','channel','transaction_type')),
                   stores=keyed([('valid_from','valid_until','leaf')])),
    'customer':dict(upstream=text,unit=text,channel=text,sold_to=keyed([('valid_from','valid_until','customer_group')]),
                    children=keyed([text])),
    'import':dict(producer=text,snapshot=text,sources=[text],totals=keyed(dict(origin=text,day=date,unit=text,quantity='decimal'))),
    'demand':dict(upstream=text,base_unit=text,types=keyed(text),conversions=keyed([('valid_from','valid_until','factor')])),
    'handover':{'day':date,'from':date,'until':date,'upstream':text,
                'posts':keyed(dict(**fields('owner backup signed_by customer submitter due'),eligible=[text]))},
    'calendar':dict(bu=text,weeks='integer',upstream=text,first_week=date,
                    locations=keyed(dict(zone=text,off=[date],extra=[date])),
                    periods=[dict(start=date,end=date,month=text,quarter=text,open='boolean')]),
    'cycle':dict(location=text,upstream=text,segments=[dict(id=text,start=date,end=date)]),
    'freeze':dict(last='integer',unit=text,batch=text,first=keyed('integer'),roles=keyed([text]),upstream=text),
    'template':dict(bu=text,items=[text],rules=[text],upstream=text,mbg_reviewers=[text],
                    templates=keyed(dict(pcg='boolean',line=text,mode=text))),
    'submission':dict(**fields('upstream auditor submitter escalate_to'),auditors=[text],submitters=[text],
                      ranges=keyed(dict(customer=text,machine=text,configs=[text]))),
    'comparison':dict(day=date,**fields('scope upstream cutoff parent_version'),leaves=[text],
                      parameters=fields('unit bucket currency'),facts=[dict(leaf=text,quantity='decimal',at=text,ref=text)]),
    'audit':dict(day=date,cutoff=text,upstream=text,actions=[fields(
        'status diff_ref operator revision object_id principal request_no source_ref after_value occurred_at audit_action before_value change_reason')]),
    'quality':dict(day=date,owner=text,window=text,cutoff=text,expected=keyed([text]),
                   paths=[dict(key=text,path=text,start=date,end=date,at=text)])
}
sql=['''BEGIN;
ALTER TABLE dp.sale_source RENAME TO source_registry;
CREATE SCHEMA planning AUTHORIZATION dp_migrate;
GRANT USAGE ON SCHEMA planning TO dp_runtime,dp_reader;''']

def table(name,spec,query,parent='dp.source_registry',depth=0):
    alias='t'+str(depth)
    upper='t'+str(depth-1) if depth else 's'
    array=isinstance(spec,list)
    mapping=isinstance(spec,dict) and '*' in spec
    columns=['source_id text NOT NULL REFERENCES dp.source_registry(id)']
    select=['q.source_id']
    pk='source_id'
    if depth:
        columns.append('parent_id bigint NOT NULL REFERENCES planning.'+parent+'(row_id)')
        select.append('q.parent_id')
        pk='parent_id'
    if mapping or array:
        field,typ,func=('code','text','jsonb_each') if mapping else ('position','bigint','jsonb_array_elements')
        spec=spec['*'] if mapping else spec[0]
        iterator='jsonb_each(e.item) x(code,value)' if mapping else 'jsonb_array_elements(e.item) WITH ORDINALITY x(value,position)'
        query=f"SELECT e.source_id,e.parent_id,x.{field},x.value item FROM ({query}) e CROSS JOIN LATERAL {iterator}"
        columns.append(field+' '+typ+' NOT NULL')
        select.append('q.'+field)
        pk+=','+field
    columns.append('row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY')
    children=[]
    def scalar(col,kind,expr):
        ident='"'+col+'"'
        columns.append(ident+' '+('numeric' if kind=='decimal' else kind))
        select.append(f'({expr})::'+('numeric' if kind=='decimal' else kind))
        return alias+'.'+ident+('::text' if kind=='decimal' else '')
    if isinstance(spec,str):
        value=scalar('value',spec,"q.item#>>'{}'")
    elif isinstance(spec,tuple):
        values=[scalar(c,date if c.startswith('valid_') else 'decimal' if c=='factor' else text,f'q.item->>{i}') for i,c in enumerate(spec)]
        value='jsonb_build_array('+','.join(values)+')'
    else:
        parts=[]
        if isinstance(spec,list):
            children.append(('entries',spec,'q.item'))
        else:
            for key,kind in spec.items():
                if isinstance(kind,str):
                    parts.extend(["'"+key+"'",scalar(key,kind,f"q.item->>'{key}'")])
                else:
                    children.append((key,kind,f"q.item->'{key}'"))
        value=None
    qualified='planning.'+name
    columns.append('UNIQUE('+pk+')')
    if children:
        columns.append('migration_input jsonb')
        select.append('q.item')
    sql.append(f'CREATE TABLE {qualified} (\n  '+',\n  '.join(columns)+'\n);')
    destinations=','.join(c.split()[0] for c in columns if not c.startswith(('row_id','UNIQUE')))
    sql.append(f'INSERT INTO {qualified} ({destinations}) SELECT '+','.join(select)+f' FROM ({query}) q;')
    for key,child,expr in children:
        source=expr.replace('q.item','migration_input')
        nested=table(name+'_'+key,child,f'SELECT source_id,row_id parent_id,{source} item FROM {qualified}',name,depth+1)
        if isinstance(spec,list):
            value=nested
        else:
            parts.extend(["'"+key+"'",nested])
    if children:
        sql.append(f'ALTER TABLE {qualified} DROP COLUMN migration_input;')
    if value is None:
        value='jsonb_build_object('+','.join(parts)+')'
    if array:
        value=f"coalesce(jsonb_agg({value} ORDER BY {alias}.position),'[]'::jsonb)"
    elif mapping:
        value=f"coalesce(jsonb_object_agg({alias}.code,{value}),'{{}}'::jsonb)"
    match=f'{alias}.parent_id={upper}.row_id' if depth else f'{alias}.source_id=s.id'
    return f'(SELECT {value} FROM {qualified} {alias} WHERE {match})'

cases=[]
for name,shape in schemas.items():
    condition="position(':' in region)=0" if name=='market' else f"split_part(region,':',1)='{name}'"
    expr=table(name,shape,f'SELECT id source_id,config item FROM dp.source_registry WHERE {condition}')
    cases.append(f'WHEN {condition} THEN {expr}')
sql.append('''CREATE VIEW dp.sale_source AS SELECT id,model,region,product_id,CASE
'''+ '\n'.join(cases)+'''
END AS config,active,expires,available FROM dp.source_registry s;
DO $$ BEGIN
 IF EXISTS (SELECT FROM dp.source_registry r LEFT JOIN dp.sale_source s USING(id)
            WHERE r.config IS DISTINCT FROM s.config) THEN
  RAISE EXCEPTION 'Source reconstruction differs, aborting migration';
 END IF;
END $$;
ALTER TABLE dp.source_registry DROP COLUMN config;
GRANT SELECT ON dp.sale_source TO dp_runtime,dp_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA planning TO dp_reader;
COMMIT;''')
Path(__file__).with_name('V015__planning_sources.sql').write_text('\n'.join(sql)+'\n')

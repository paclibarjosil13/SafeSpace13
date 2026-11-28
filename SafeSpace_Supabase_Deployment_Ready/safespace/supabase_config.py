"""Supabase PostgreSQL connection. Service-role credentials are server-side only."""
import os
import uuid
from datetime import datetime, timezone
from functools import lru_cache

@lru_cache(maxsize=1)
def get_client():
    from supabase import create_client
    url = os.environ.get('SUPABASE_URL', '').strip()
    key = os.environ.get('SUPABASE_SERVICE_ROLE_KEY', '').strip()
    if not url or not key:
        raise RuntimeError('Supabase is not configured. Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY.')
    return create_client(url, key)

class FieldFilter:
    def __init__(self, field, op, value):
        self.field, self.op, self.value = field, op, value
        self.field_path, self.op_string = field, op

SERVER_TIMESTAMP = "__SAFESPACE_SERVER_TIMESTAMP__"
def _clean(row):
    now=datetime.now(timezone.utc).isoformat()
    return {k:(now if v == SERVER_TIMESTAMP else v) for k,v in row.items()}

class Snapshot:
    def __init__(self, row): self._row = row; self.id = str(row.get('id')) if row else None; self.exists = bool(row)
    def to_dict(self):
        row=dict(self._row or {})
        for key in ('created_at','updated_at'):
            value=row.get(key)
            if isinstance(value,str):
                try: row[key]=datetime.fromisoformat(value.replace('Z','+00:00'))
                except ValueError: pass
        return row

class Query:
    def __init__(self, client, table, filters=(), max_rows=5000): self.client,self.table,self.filters,self.max_rows=client,table,list(filters),max_rows
    def where(self, filter): return Query(self.client,self.table,[*self.filters,filter],self.max_rows)
    def limit(self, n): return Query(self.client,self.table,self.filters,min(n,self.max_rows))
    def _query(self):
        q=self.client.table(self.table).select('*')
        for f in self.filters:
            if f.op == '==': q=q.eq(f.field,f.value)
            elif f.op == '>=': q=q.gte(f.field,f.value)
            elif f.op == '<=': q=q.lte(f.field,f.value)
        return q.limit(self.max_rows)
    def stream(self):
        # Supabase/PostgREST commonly caps a response at 1,000 rows; page explicitly.
        rows=[]
        page_size=1000
        while len(rows) < self.max_rows:
            start=len(rows)
            batch=self._query().range(start, min(start+page_size, self.max_rows)-1).execute().data or []
            rows.extend(batch)
            if len(batch) < page_size: break
        return [Snapshot(r) for r in rows[:self.max_rows]]
    def get(self): return self.stream()

class Document:
    def __init__(self, client, table, doc_id=None): self.client,self.table,self.doc_id=client,table,(doc_id or str(uuid.uuid4()))
    def get(self):
        if not self.doc_id: return Snapshot(None)
        data=self.client.table(self.table).select('*').eq('id',self.doc_id).limit(1).execute().data or []
        return Snapshot(data[0] if data else None)
    def set(self, data):
        row=_clean(dict(data))
        if self.doc_id: row['id']=self.doc_id
        row={k:v for k,v in row.items() if v is not None or k not in ('created_at','updated_at')}
        self.client.table(self.table).upsert(row).execute()
    def update(self, data): self.client.table(self.table).update(_clean(dict(data))).eq('id',self.doc_id).execute()
    def delete(self): self.client.table(self.table).delete().eq('id',self.doc_id).execute()

class Collection(Query):
    def __init__(self, client, table): super().__init__(client,table)
    def document(self, doc_id=None): return Document(self.client,self.table,doc_id)

class Batch:
    def __init__(self): self.ops=[]
    def delete(self, ref): self.ops.append(ref)
    def commit(self):
        for ref in self.ops: ref.delete()

class SupabaseDB:
    def __init__(self, client): self.client=client
    def collection(self, table): return Collection(self.client,table)
    def batch(self): return Batch()

@lru_cache(maxsize=1)
def get_db(): return SupabaseDB(get_client())

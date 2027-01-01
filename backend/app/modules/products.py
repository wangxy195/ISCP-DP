"""DP-01-001 / P01. Released snapshots only, within the server's demo identity."""
import os
from datetime import date
from uuid import uuid4
from fastapi import APIRouter, HTTPException, Query, Response
from psycopg import OperationalError
from psycopg.rows import dict_row
from app.core.local import connect

router = APIRouter(prefix="/api/dp/v1", tags=["DP-01-001"])

def read(response, scope=None, version=None, day=None, search="", parent=""):
    if os.getenv("DP_ENV") != "demo":
        raise HTTPException(404)
    # The local reader is selected at process startup, never from the client.
    actor = os.getenv("DP_PRODUCT_READER", "editor")
    request_id = uuid4()
    response.headers.update({"Cache-Control":"no-store","X-Request-ID":str(request_id)})
    try:
        with connect() as conn, conn.cursor(row_factory=dict_row) as cur:
            cur.execute("""SELECT DISTINCT model FROM dp.grant_scope
                WHERE tenant='T-DEMO' AND bu='MBG' AND actor=%s AND full_scope ORDER BY model""",(actor,))
            allowed = [r["model"] for r in cur]
            result = {"request_id":request_id}
            status = 200
            if scope is None:
                result["items"] = allowed
            elif scope not in allowed:
                status = 404
            else:
                cur.execute("""SELECT id, version_code, snapshot_id, window_from, window_to, is_current
                    FROM dp.product_version WHERE tenant='T-DEMO' AND bu='MBG' AND model=%s
                    ORDER BY is_current DESC,version_code DESC""",(scope,))
                versions = cur.fetchall()
                if version is None:
                    result["items"] = versions
                else:
                    info = next((v for v in versions if v["id"]==version),None)
                    if not info:
                        status = 404
                    elif not info["window_from"] <= day < info["window_to"]:
                        status = 422
                    else:
                        status, items = paths(cur,version,day,search,parent)
                        result["items"] = items
            cur.execute("""INSERT INTO dp.audit(request_id,actor,model,action,result)
                VALUES(%s,%s,%s,'DP-01-001.read',%s)""",
                (request_id,actor,scope or '*',str(status)))
    except (OperationalError,RuntimeError,KeyError,OSError):
        raise HTTPException(503,"Service unavailable") from None
    if status!=200:
        raise HTTPException(status,{404:"Not found",422:"E102",409:"E103"}[status],
                            headers={"Cache-Control":"no-store","X-Request-ID":str(request_id)})
    return result

def paths(cur,version,day,search,parent):
    parts = parent.split("/") if parent else []
    if len(parts)>3 or any(not p for p in parts):
        raise HTTPException(422,"Invalid parent")
    columns = ("family","model_code","mtm","sku")
    # Only fixed column names enter the SQL. Prefix values are bound separately.
    filters = " AND ".join(f"{k}=%s" for k in columns[:len(parts)]) or "true"
    active = """WITH active AS (
        SELECT sku,family,model_code,mtm,valid_from,valid_to,in_scope AS plannable,
        color,memory,storage,count(*) OVER(PARTITION BY sku) AS matches
        FROM dp.product_path WHERE version_id=%s AND valid_from<=%s AND valid_to>%s) """
    params=[version,day,day,*parts]
    if search or len(parts)==3:
        cur.execute(active+f"""SELECT * FROM active WHERE {filters}
           AND (strpos(lower(sku),lower(%s))>0 OR %s IN (family,model_code,mtm))
           ORDER BY (sku=%s) DESC,sku LIMIT 50""",[*params,search,search,search])
    else:
        col=columns[len(parts)]
        cur.execute(active+f"""SELECT {col} AS node,max(matches) AS matches FROM active
           WHERE {filters} GROUP BY {col} ORDER BY {col} LIMIT 50""",params)
    rows=cur.fetchall()
    if any(row.pop("matches")!=1 for row in rows):
        return 409,[]
    return 200,rows

@router.get("/product-scopes")
def scopes(response:Response):
    return read(response)

@router.get("/versions")
def versions(response:Response,scope_id:str=Query(min_length=1,max_length=64)):
    return read(response,scope_id)

@router.get("/versions/{version_id}/tree")
def tree(response:Response,version_id:int,scope_id:str,as_of:date,
         q:str=Query("",max_length=64),parent_id:str=Query("",max_length=192)):
    return read(response,scope_id,version_id,as_of,q.strip(),parent_id)

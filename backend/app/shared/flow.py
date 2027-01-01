"""Local demonstration flow. Identity comes from the demo adapter only."""
from uuid import uuid4
from app.core.local import connect

def command(actor, model, action, key=None, rev=None):
    rid = uuid4()
    role = {"submit":"editor", "approve":"reviewer","publish":"publisher",
            "export":"auditor","list":None}[action]
    with connect() as db:
        roles = {r[0] for r in db.execute(
            "SELECT role FROM dp.grant_scope WHERE actor=%s AND tenant='T-DEMO' AND bu='MBG' AND model=%s",
            (actor,model))}
        status, data = 200, {}
        if not roles:
            status = 404
        elif role and role not in roles:
            status = 403
        elif action == "submit":
            key = uuid4()
            db.execute("INSERT INTO dp.review(id,tenant,bu,model,editor) VALUES (%s,'T-DEMO','MBG',%s,%s)",
                       (key,model,actor))
            data = {"id":key,"rev":1}
        elif action in ("list","export"):
            rows=db.execute("""SELECT id,editor,state,rev FROM dp.review
             WHERE tenant='T-DEMO' AND bu='MBG' AND model=%s ORDER BY id LIMIT 50""",(model,))
            data = {"items":[dict(zip(("id","editor","state","rev"),row)) for row in rows]}
        else:
            found = db.execute("""SELECT editor,state,rev FROM dp.review
               WHERE tenant='T-DEMO' AND bu='MBG' AND model=%s AND id=%s FOR UPDATE""",(model,key)).fetchone()
            if not found:
                status=404
            elif action=="approve" and found[0]==actor:
                status=403
            elif rev!=found[2] or found[1]!=("submitted" if action=="approve" else "approved"):
                status=409
            else:
                if action=="approve":
                    db.execute("UPDATE dp.review SET state='approved',reviewer=%s,rev=rev+1 WHERE id=%s",(actor,key))
                else:
                    db.execute("UPDATE dp.review SET state='published',rev=rev+1 WHERE id=%s",(key,))
                    for target in ("mock-a","mock-b"):
                        db.execute("INSERT INTO dp.delivery(event_id,target) VALUES (%s,%s)",(key,target))
                data={"id":key,"rev":rev+1}
        db.execute("INSERT INTO dp.audit(request_id,actor,model,action,result) VALUES (%s,%s,%s,%s,%s)",
                   (rid,actor,model,action,str(status)))
    return status, {"request_id":rid,**data}

def claim():
    with connect() as db:
        return db.execute("""WITH candidate AS (
          SELECT event_id,target FROM dp.delivery WHERE ack_at IS NULL AND attempt<5
          AND (lease_until IS NULL OR lease_until<now()) ORDER BY attempt,event_id,target
          LIMIT 1 FOR UPDATE SKIP LOCKED)
          UPDATE dp.delivery d SET attempt=attempt+1,lease_until=now()+interval '30 seconds',lease_id=%s
          FROM candidate c WHERE (d.event_id,d.target)=(c.event_id,c.target)
          RETURNING d.event_id,d.target,d.lease_id""",(uuid4(),)).fetchone()

def acknowledge(job):
    with connect() as db:
        return db.execute("""UPDATE dp.delivery SET ack_at=now() WHERE event_id=%s AND target=%s
          AND lease_id=%s AND lease_until>now() AND ack_at IS NULL""",job).rowcount

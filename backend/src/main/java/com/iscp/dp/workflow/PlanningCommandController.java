package com.iscp.dp.workflow;

import java.time.*;
import java.util.*;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.interceptor.TransactionAspectSupport;
import org.springframework.web.bind.annotation.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.*;
import static com.iscp.dp.workflow.SnapshotDigest.digest;

@Transactional
public abstract class PlanningCommandController extends RecordsController {
    protected final PlanningInput input;
    protected PlanningCommandController(JdbcTemplate db,String feature,String prefix,String filters,String consumer,String fields) {
        super(db,feature,prefix,filters);
        input=new PlanningInput(prefix,consumer,fields);
    }

    protected void ensure(boolean ok,String code,Object... extra) {
        if (ok) return;
        var detail=new LinkedHashMap<String,Object>();
        detail.put("code",code);
        detail.put("error_id",feature+"."+code);
        for (int i=0;i<extra.length;i+=2) detail.put((String)extra[i],extra[i+1]);
        int status=code.equals("E101")?403:Set.of("E105","E106","E107","E108").contains(code)?409:422;
        throw new Denied(status,detail);
    }

    @PostMapping({"/save","/checks","/submit","/tasks/claim","/tasks/transfer","/decision","/retry","/demo/receipt"})
    public ResponseEntity<?> change(@RequestParam("scope_id") String scope,@RequestParam String region,
            @RequestHeader(value="X-Demo-Actor",required=false) String actor,@RequestHeader("If-Match") int rev,
            @RequestHeader("Idempotency-Key") String key,@RequestBody ObjectNode body,jakarta.servlet.http.HttpServletRequest request) {
        ObjectNode data;
        try {
            data=input.command(body);
        } catch (IllegalArgumentException ex) {
            return ResponseEntity.status(422).body(Map.of("detail","Invalid command"));
        }
        String route=(String)request.getAttribute(org.springframework.web.servlet.HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE);
        String op=route.substring(route.indexOf('/',route.indexOf("/features/")+10)+1);
        return dispatch(scope,region,actor,rev,key,op,data);
    }

    protected ResponseEntity<?> dispatch(String scope,String region,String actor,int rev,String key,String op,ObjectNode data) {
        if (rev<1 || key.isEmpty() || key.length()>128) return ResponseEntity.status(422).build();
        var reply=read(scope,region,actor,"COMMAND","",c -> {
            var tx=TransactionAspectSupport.currentTransactionStatus();
            Object savepoint=tx.createSavepoint();
            UUID rid=UUID.randomUUID();
            try {
                String role=switch(op) {
                    case "retry","demo/receipt" -> "publisher";
                    case "decision","tasks/claim","tasks/transfer" -> "reviewer";
                    default -> "editor";
                };
                ensure(c.grant().metrics() && c.grant().roles().contains(role),"E101");
                db.queryForList("SELECT pg_advisory_xact_lock(hashtext(?),hashtext(?))",c.scope(),c.region());
                var prior=db.queryForList("""
                    SELECT fingerprint,result::text FROM dp.sale_action WHERE model=? AND region=? AND actor=? AND idem=?
                    """,c.scope(),c.region(),actor,key);
                String fingerprint=digest(op,rev,data);
                if (!prior.isEmpty()) {
                    ensure(fingerprint.equals(prior.getFirst().get("fingerprint")),"E108");
                    return JSON.readTree((String)prior.getFirst().get("result"));
                }
                var result=execute(c,op,rev,data,rid);
                UUID version=UUID.fromString(result.get("version_id").asString());
                if (prefix.equals("audit:")) result.put("audit_revision",db.queryForObject(
                    "SELECT rev FROM dp.sale_version WHERE id=?",Integer.class,version));
                result.put("request_id",rid.toString());
                audit(c,op,200,rid);
                db.update("""
                    INSERT INTO dp.sale_action(request_id,model,region,actor,op,idem,fingerprint,version_id,result,note)
                    VALUES(?,?,?,?,?,?,?,?,?::jsonb,?)
                    """,rid,c.scope(),c.region(),actor,op,key,fingerprint,version,result.toString(),
                    op.equals("declarations")?null:data.path("note").asString(""));
                return result;
            } catch (NoSuchElementException ex) {
                tx.rollbackToSavepoint(savepoint);
                audit(c,op,404,rid);
                throw new Denied(404,"Not Found");
            } catch (Denied ex) {
                tx.rollbackToSavepoint(savepoint);
                audit(c,op,ex.status,rid);
                throw ex;
            } finally {
                tx.releaseSavepoint(savepoint);
            }
        });
        return reply.getStatusCode().is2xxSuccessful() && op.equals("checks")?
            ResponseEntity.accepted().body(reply.getBody()):reply;
    }

    private void audit(Context c,String op,int status,UUID rid) {
        db.update("INSERT INTO dp.audit(request_id,actor,model,action,result) VALUES(?,?,?,?,?)",
            rid,c.actor(),c.scope(),feature+"."+op,Integer.toString(status));
    }

    protected ObjectNode version(Context c,UUID id) {
        return (ObjectNode)JSON.readTree(first(db.queryForList("""
            SELECT to_jsonb(v)::text FROM dp.sale_version v WHERE model=? AND region=? AND id=?
            """,String.class,c.scope(),c.region(),id)));
    }

    protected void persist(ObjectNode v) {
        db.update("UPDATE dp.sale_version SET rev=?,state=?,doc=?::jsonb,source_id=? WHERE id=?::uuid",
            v.get("rev").asInt(),v.get("state").asString(),v.get("doc").toString(),
            v.get("source_id").asString(),v.get("id").asString());
    }

    protected ArrayNode lines(PlanningSource source,ObjectNode body,ObjectNode doc,String region) {
        ensure(body.hasNonNull("lines"),doc==null?"E102":"E106");
        return (ArrayNode)body.get("lines");
    }

    protected ArrayNode prepareReplacement(Context c,PlanningSource source,ObjectNode body,ObjectNode doc,ArrayNode incoming) {
        return incoming;
    }

    protected void parent(PlanningSource source,ObjectNode doc) {}
    protected void window(JsonNode evidence) {}
    protected void validateReview(PlanningSource source,JsonNode report,Set<String> eligible) {}
    protected void validateConfirmation(PlanningSource source,JsonNode report,ObjectNode task,String user,ObjectNode body,int rev) {}
    protected JsonNode content(JsonNode rows) { return rows; }
    protected void compensate(ObjectNode result,JsonNode previous,JsonNode event) {}

    protected ObjectNode execute(Context c,String op,int rev,ObjectNode body,UUID request) {
        int gen=db.queryForObject("SELECT coalesce(max(generation),0) FROM dp.sale_event WHERE model=? AND region=?",
            Integer.class,c.scope(),c.region());
        var reader=new PlanningSource.Reader(db,c.scope());
        String user=c.actor(),sourceId=body.path("source_id").asString("");
        if (op.equals("save") && !body.hasNonNull("version_id")) {
            ensure(rev==gen+1 && db.queryForList("SELECT id FROM dp.sale_version WHERE model=? AND region=? AND state<>'CONFIRMED'",
                c.scope(),c.region()).isEmpty(),"E107","generation",gen);
            ensure(!sourceId.isEmpty(),"E102");
            var s=reader.get(c.region(),sourceId);
            ensure(s.valid(),"E105");
            var doc=JSON.createObjectNode().put("base",gen).put("source_hash",s.hash()).put("round",0);
            doc.putArray("editors").add(user);
            doc.set("lines",prepareReplacement(c,s,body,null,lines(s,body,null,c.region())));
            parent(s,doc);
            UUID id=UUID.randomUUID();
            db.update("""
                INSERT INTO dp.sale_version(id,model,region,source_id,rev,state,doc)
                VALUES(?,?,?,?,1,'DRAFT',?::jsonb)
                """,id,c.scope(),c.region(),s.id(),doc.toString());
            return JSON.createObjectNode().put("version_id",id.toString()).put("rev",1).put("state","DRAFT");
        }
        ensure(body.hasNonNull("version_id"),"E102");
        UUID id=UUID.fromString(body.get("version_id").asString());
        var v=version(c,id);
        var doc=(ObjectNode)v.get("doc");
        var task=(ObjectNode)doc.get("task");
        String state=v.get("state").asString();
        var result=JSON.createObjectNode().put("version_id",id.toString());
        if (op.equals("retry") || op.equals("demo/receipt")) return delivery(c,id,body,rev,op,result);
        var editors=new TreeSet<String>();
        for (var actor:doc.get("editors")) editors.add(actor.asString());
        if (op.startsWith("tasks/") || op.equals("decision")) {
            ensure(task!=null && state.equals("REVIEW") && task.get("id").equals(body.get("task_id"))
                && task.get("rev").asInt()==body.path("task_rev").asInt(-1),"E106");
            ensure(!editors.contains(user) && !user.equals(task.get("submitter").asString()),"E101");
        }
        ensure(v.get("rev").asInt()==rev && doc.get("base").asInt()==gen,"E107","current_rev",v.get("rev"),"generation",gen);
        var s=reader.get(c.region(),v.get("source_id").asString());
        if (op.equals("save") && !sourceId.isEmpty() && !sourceId.equals(s.id())) {
            ensure(!body.path("edit_leaf").asBoolean(false) && Set.of("DRAFT","READY","RETURNED").contains(state),"E106");
            s=reader.get(c.region(),sourceId);
            ensure(s.valid(),"E105");
            doc.put("source_hash",s.hash());
            parent(s,doc);
            v.put("source_id",sourceId);
            state="RETURNED";
        }
        String decision=body.path("decision").asString("");
        if (!op.startsWith("tasks/") && !(op.equals("decision") && decision.equals("return")))
            ensure(s.valid() && s.hash().equals(doc.get("source_hash").asString()),"E105");
        if (op.equals("save")) {
            ensure(Set.of("DRAFT","READY","RETURNED").contains(state),"E106");
            var rows=prepareReplacement(c,s,body,doc,lines(s,body,doc,c.region()));
            if (!rows.equals(doc.get("lines")) || state.equals("RETURNED")) {
                editors.add(user);
                doc.set("editors",JSON.valueToTree(editors));
                doc.set("lines",rows);
                doc.remove("report_id");
                doc.remove("task");
                v.put("rev",rev+1).put("state","DRAFT");
            }
        } else if (op.equals("checks")) {
            ensure(Set.of("DRAFT","READY").contains(state),"E106");
            doc.put("job",request.toString()).put("requested_by",user);
            doc.remove("report_id");
            v.put("state","CHECKING");
            result.put("report_id",request.toString());
        } else if (op.equals("submit")) {
            ensure(state.equals("READY") && body.get("report_id").equals(doc.get("report_id")),"E107");
            var report=evidence(id,doc.get("report_id").asString());
            ensure(report.get("rev").asInt()==rev && report.get("errors").asInt()==0 && report.get("checked").asInt()>0,"E107");
            window(report);
            var eligible=new HashSet<>(reviewers(c));
            eligible.removeAll(editors);
            eligible.remove(user);
            validateReview(s,report,eligible);
            ensure(!eligible.isEmpty(),"E106");
            int round=doc.get("round").asInt()+1;
            doc.put("round",round);
            var now=db.queryForObject("SELECT now()",OffsetDateTime.class).atZoneSameInstant(ZoneId.of("Asia/Shanghai"));
            task=doc.putObject("task").put("id",UUID.randomUUID().toString()).put("rev",1).putNull("owner")
                .put("submitter",user).put("round",round).put("due",ReviewCalendar.deadline(now,8).toOffsetDateTime().toString())
                .put("remind",ReviewCalendar.deadline(now,6).toOffsetDateTime().toString());
            result.set("task",task);
            v.put("state","REVIEW");
        } else {
            task.put("rev",task.get("rev").asInt()+1);
            String owner=task.path("owner").asString("");
            if (op.equals("tasks/claim")) {
                ensure(owner.isEmpty(),"E106");
                task.put("owner",user);
            } else if (op.equals("tasks/transfer")) {
                var allowed=reviewers(c);
                String recipient=body.path("recipient").asString("");
                ensure(!owner.isEmpty() && (user.equals(owner) || !allowed.contains(owner)),"E101");
                ensure(!body.get("note").asString().isEmpty() && allowed.contains(recipient) && !editors.contains(recipient)
                    && !recipient.equals(owner) && !recipient.equals(task.get("submitter").asString()),"E101");
                result.put("previous",owner);
                task.put("owner",recipient);
            } else {
                ensure(owner.equals(user),"E101");
                ensure(!decision.isEmpty() && body.get("report_id").equals(doc.get("report_id")),"E106");
                task.put("decision",decision).put("note",body.get("note").asString());
                if (decision.equals("return")) {
                    ensure(!body.get("note").asString().isEmpty(),"E102");
                    v.put("state","RETURNED");
                } else {
                    var report=evidence(id,doc.get("report_id").asString());
                    ensure(report.get("rev").asInt()==rev && s.hash().equals(report.get("source_hash").asString()),"E105");
                    window(report);
                    validateConfirmation(s,report,task,user,body,rev);
                    v.put("state","CONFIRMED");
                    persist(v);
                    result.set("event",publish(c,v,report));
                }
            }
            result.set("task",task);
        }
        persist(v);
        return result.put("rev",v.get("rev").asInt()).put("state",v.get("state").asString());
    }

    private ObjectNode publish(Context c,ObjectNode v,JsonNode report) {
        var doc=v.get("doc");
        int generation=doc.get("base").asInt()+1;
        UUID event=UUID.randomUUID();
        String version=v.get("id").asString();
        var payload=JSON.createObjectNode().put("type",feature.toLowerCase(Locale.ROOT).replace("-","")+".confirmed.v1")
            .put("scope",c.scope()).put("region",c.region().substring(prefix.length())).put("generation",generation)
            .put("version_id",version).put("source_id",v.get("source_id").asString())
            .put("report_id",doc.get("report_id").asString()).put("event_id",event.toString())
            .put("result_hash",digest(report)).put("consumer",input.consumer);
        if (input.traced()) {
            var scope=List.of(c.scope(),c.region(),version,generation);
            var rows=content(report.get("rows"));
            payload.put("release_id",UUID.randomUUID().toString());
            var hashes=payload.putObject("digests");
            for (String name:List.of(input.consumer,"TASK-CACHE")) hashes.put(name,digest(scope,name,rows));
            if (prefix.equals("comparison:")) payload.set("parent_version",report.path("lineage").get("parent_version"));
        }
        db.update("""
            INSERT INTO dp.sale_event(id,version_id,model,region,generation,payload) VALUES(?,?::uuid,?,?,?,?::jsonb)
            """,event,version,c.scope(),c.region(),generation,payload.toString());
        for (String name:List.of(input.consumer,"TASK-CACHE"))
            db.update("INSERT INTO dp.sale_delivery(event_id,target,seq,status) VALUES(?,?,0,'pending')",event,name);
        return payload;
    }

    protected ArrayNode selectFields(JsonNode rows,String fields) {
        var selected=JSON.createArrayNode();
        var names=fields.split(" ");
        for (var row:rows) {
            var item=selected.addObject();
            for (String name:names) item.set(name,row.get(name));
        }
        return selected;
    }

    private ObjectNode delivery(Context c,UUID id,ObjectNode b,int rev,String op,ObjectNode result) {
        var event=event(id,null);
        ensure(event!=null && event.get("id").equals(b.get("event_id")),"E106");
        var match=event.get("targets").valueStream().filter(row->row.get("target").equals(b.get("target"))).findFirst();
        ensure(match.isPresent(),"E102");
        var target=match.get();
        String name=target.get("target").asString(),current=target.path("status").asString();
        String eventId=event.get("id").asString();
        result.put("event_id",eventId);
        if (input.traced()) {
            ensure(target.get("release_id").equals(b.get("release_id")) && target.get("payload_digest").equals(b.get("payload_digest")),"E108");
            result.set("release_id",b.get("release_id"));
            result.set("payload_digest",b.get("payload_digest"));
            result.put("destination",name);
        }
        String outcome=b.path("outcome").asString("");
        if (op.equals("retry")) {
            ensure(current.equals("failed"),"E106");
            outcome="pending";
        } else if (current.equals("acked") && outcome.equals("acked")) {
            if (input.traced()) result.put("receipt",target.get("receipt").asString()).put("applied",false);
            return result.put("status","acked").put("seq",target.get("seq").asInt());
        } else ensure(current.equals("pending") && !outcome.isEmpty(),"E106");
        ensure(target.get("seq").asInt()+1==rev,"E107");
        if (input.traced()) {
            result.put("retry_seq",rev/2);
            if (outcome.equals("acked")) {
                var prior=db.queryForList("""
                    SELECT to_jsonb(e)::text FROM dp.sale_event e JOIN dp.sale_delivery d ON d.event_id=e.id
                    WHERE e.model=? AND e.region=? AND d.target=? AND d.status='acked'
                    ORDER BY e.generation DESC LIMIT 1
                    """,String.class,c.scope(),c.region(),name);
                var previous=prior.isEmpty()?null:JSON.readTree(prior.getFirst());
                boolean apply=previous==null || previous.get("generation").asLong()<event.get("generation").asLong();
                result.put("receipt",digest(eventId,name,"acked")).put("applied",apply);
                if (apply && name.equals("DP-07-001")) compensate(result,previous,event);
            }
        }
        db.update("INSERT INTO dp.sale_delivery(event_id,target,seq,status) VALUES(?::uuid,?,?,?)",eventId,name,rev,outcome);
        return result.put("status",outcome).put("seq",rev);
    }
}

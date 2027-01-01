package com.iscp.dp.dp01.dp01001.approval;

import java.time.*;
import java.util.*;
import org.springframework.http.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.ObjectNode;
import static com.iscp.dp.dp01.dp01001.approval.Dp01001ReviewEvidence.*;

@RestController
@Transactional
@RequestMapping("/api/dp/v1")
public class Dp01001ApprovalController {
    private final JdbcTemplate db;
    private final JsonMapper json;

    public Dp01001ApprovalController(JdbcTemplate db,JsonMapper json) {
        this.db=db;
        this.json=json;
    }

    @ExceptionHandler(Failure.class)
    public ResponseEntity<?> failure(Failure error) {
        return ResponseEntity.status(error.status).body(Map.of("detail",error.detail));
    }

    private ObjectNode query(String sql,Object... args) {
        var rows=db.queryForList("SELECT to_jsonb(t)::text FROM ("+sql+") t",String.class,args);
        return rows.isEmpty()?null:(ObjectNode)json.readTree(rows.getFirst());
    }

    private record Review(String scope,String actor,Set<String> roles,Set<String> candidates,Set<String> editors,
                          boolean quantity,JsonNode policy,ObjectNode draft,ObjectNode task,ObjectNode report) {
        long id() { return draft.get("id").asLong(); }
        long rev() { return draft.get("rev").asLong(); }
        long generation() { return policy.get("generation").asLong(); }
        boolean state(String state) { return draft.get("state").asString().equals(state); }
        boolean status(String status) { return task!=null && status.equals(task.get("status").asString()); }
        UUID taskId() { return task==null?null:UUID.fromString(task.get("id").asString()); }
    }

    private Review load(String scope,String actor,Long version) {
        if (!actor.matches("[a-z0-9]{1,32}") || scope.isBlank() || scope.length()>64)
            throw new Failure(422,"Invalid scope or actor");
        var roles=new TreeSet<String>();
        var candidates=new TreeSet<String>();
        boolean known=false,quantity=false;
        for (var g:db.queryForList("""
            SELECT actor,role,full_scope,quantity FROM dp.grant_scope
            WHERE model=? AND tenant='T-DEMO' AND bu='MBG'
            """,scope)) {
            boolean self=actor.equals(g.get("actor"));
            known|=self;
            if (!Boolean.TRUE.equals(g.get("full_scope"))) continue;
            if ("reviewer".equals(g.get("role"))) candidates.add((String)g.get("actor"));
            if (self) {
                roles.add((String)g.get("role"));
                quantity|=Boolean.TRUE.equals(g.get("quantity"));
            }
        }
        if (!known) throw new Failure(404,"Not Found");
        require(!roles.isEmpty(),"E108");
        var policy=query("SELECT * FROM dp.mapping_policy WHERE tenant='T-DEMO' AND bu='MBG' AND model=?"+
            (version==null?"":" FOR UPDATE"),scope);
        require(policy!=null,"E114");
        if (version!=null && db.queryForList("""
            SELECT d.id FROM dp.mapping_draft d JOIN dp.product_version v ON v.id=d.base_id
            WHERE d.id=? AND v.model=? AND v.tenant='T-DEMO' AND v.bu='MBG' FOR UPDATE OF d
            """,version,scope).isEmpty()) throw new Failure(404,"Not Found");
        var d=query("""
            SELECT d.*,v.is_current,v.version_code AS base_code,v.window_from,v.window_to,r.paths,r.substitutions
            FROM dp.mapping_draft d JOIN dp.product_version v ON v.id=d.base_id
            JOIN dp.mapping_revision r ON (r.draft_id,r.rev)=(d.id,d.rev)
            WHERE v.model=? AND v.tenant='T-DEMO' AND v.bu='MBG' AND (?::bigint IS NULL OR d.id=?)
            ORDER BY d.id DESC LIMIT 1
            """,scope,version,version);
        if (d==null) throw new Failure(404,"Not Found");
        long id=d.get("id").asLong();
        var editors=new HashSet<>(db.queryForList("SELECT DISTINCT actor FROM dp.mapping_revision WHERE draft_id=?",String.class,id));
        var task=query("SELECT * FROM dp.mapping_task WHERE draft_id=? ORDER BY round_no DESC LIMIT 1",id);
        var report=task!=null && !"draft".equals(d.get("state").asString())?
            query("SELECT * FROM dp.mapping_check WHERE id=?::uuid",task.get("report_id").asString()):
            query("SELECT * FROM dp.mapping_check WHERE draft_id=? AND rev=? ORDER BY created_at DESC LIMIT 1",id,d.get("rev").asLong());
        return new Review(scope,actor,roles,candidates,editors,quantity,policy,d,task,report);
    }

    @GetMapping("/mapping-review")
    public ResponseEntity<?> view(@RequestParam("scope_id") String scope,@RequestHeader("X-Demo-Actor") String actor) {
        Review r=load(scope.strip(),actor,null);
        if (r.report!=null && !r.quantity) {
            var proof=(ObjectNode)r.report.get("evidence");
            for (String field:List.of("total","moved","before","after")) proof.remove(field);
            for (var row:proof.path("facts")) ((ObjectNode)row).remove("qty");
        }
        r.candidates.removeAll(r.editors);
        if (r.task!=null) r.candidates.remove(r.task.get("submitter").asString());
        var version=json.createObjectNode();
        for (String k:List.of("id","rev","code","base_id","base_code","source_ref","state")) version.set(k,r.draft.get(k));
        Map<String,Object> result=new LinkedHashMap<>();
        result.put("draft",version);
        result.put("generation",r.generation());
        result.put("roles",r.roles);
        result.put("candidates",r.candidates);
        result.put("task",r.task);
        result.put("report",r.report);
        result.put("publication",query("SELECT event_id,version_id,generation FROM dp.mapping_publication WHERE task_id=?",r.taskId()));
        result.put("history",db.queryForList("""
            SELECT round_no,owner_name,status,decision,issue FROM dp.mapping_task WHERE draft_id=? ORDER BY round_no DESC
            """,r.id()));
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(result);
    }

    record Command(UUID report_id,String content_hash,UUID task_id,Long task_rev,Integer round_no,String note,
                   String issue,Boolean acknowledge,String decision,String recipient,Long base_id,Long generation) {
        Command {
            task_rev=task_rev==null?0L:task_rev;
            round_no=round_no==null?0:round_no;
            acknowledge=Boolean.TRUE.equals(acknowledge);
            note=Objects.toString(note,"").strip();
            issue=Objects.toString(issue,"").strip();
            recipient=Objects.toString(recipient,"").strip();
            content_hash=Objects.toString(content_hash,"").strip();
            if (note.length()>500 || issue.length()>300) throw new Failure(422,"Invalid note or issue");
        }
    }

    @PostMapping("/versions/{id}/{op:checks|submit|review|transition|publish}")
    public ResponseEntity<?> command(@PathVariable long id,@PathVariable String op,@RequestParam("scope_id") String scope,
            @RequestHeader("X-Demo-Actor") String actor,@RequestHeader("If-Match") long rev,
            @RequestHeader("Idempotency-Key") String key,@RequestBody(required=false) Command body) {
        if (op.equals("checks")) body=new Command(null,"",null,0L,0,"","",false,null,"",null,null);
        if (body==null) throw new Failure(422,"Missing body");
        if (op.equals("review") || op.equals("transition")) {
            var choices=op.equals("review")?List.of("return","approve"):List.of("withdraw","reopen","revoke");
            require(body.decision!=null && choices.contains(body.decision),"E107");
            op=body.decision;
        }
        return dispatch(scope.strip(),actor,id,rev,key,op,body);
    }

    @PostMapping("/tasks/{task}/{op:claim|transfer}")
    public ResponseEntity<?> task(@PathVariable UUID task,@PathVariable String op,@RequestParam("version_id") long id,
            @RequestParam("scope_id") String scope,@RequestHeader("X-Demo-Actor") String actor,
            @RequestHeader("If-Match") long rev,@RequestHeader("Idempotency-Key") String key,@RequestBody Command body) {
        require(task.equals(body.task_id),"E107");
        return dispatch(scope.strip(),actor,id,rev,key,op,body);
    }

    private ResponseEntity<?> dispatch(String scope,String actor,long id,long rev,String key,String op,Command body) {
        if (rev<1 || key.isEmpty() || key.length()>128) throw new Failure(422,"Invalid request headers");
        var r=load(scope,actor,id);
        ObjectNode payload=json.valueToTree(body);
        payload.put("rev",rev);
        var previous=query("""
            SELECT payload=?::jsonb AS matches,result FROM dp.mapping_action
            WHERE draft_id=? AND actor=? AND action=? AND idem=?
            """,payload.toString(),id,actor,op,key);
        if (previous!=null) {
            require(previous.get("matches").asBoolean(),"E109");
            return ResponseEntity.ok(previous.get("result"));
        }
        require(r.rev()==rev,"E107");
        UUID request=UUID.randomUUID();
        Map<String,Object> result;
        try {
            result=new LinkedHashMap<>(execute(r,op,body,key));
        } catch (Failure error) {
            if (error.status!=403) throw error;
            audit(request,r,op,"403");
            return failure(error);
        }
        result.put("request_id",request);
        db.update("""
            INSERT INTO dp.mapping_action(request_id,draft_id,actor,action,idem,payload,result)
            VALUES(?,?,?,?,?,?::jsonb,?::jsonb)
            """,request,id,actor,op,key,payload.toString(),json.writeValueAsString(result));
        audit(request,r,op,"200");
        return ResponseEntity.ok(result);
    }

    private void audit(UUID id,Review r,String op,String status) {
        db.update("INSERT INTO dp.audit(request_id,actor,model,action,result) VALUES(?,?,?,?,?)",
            id,r.actor,r.scope,"DP-01-001."+op,status);
    }

    private void notice(UUID task,String kind,String recipient) {
        db.update("INSERT INTO dp.mapping_notice(task_id,kind,recipient) VALUES(?,?,?) ON CONFLICT DO NOTHING",
            task,kind,recipient);
    }

    static ZonedDateTime deadline(ZonedDateTime now,int hours) {
        Duration remaining=Duration.ofHours(hours);
        while (!remaining.isZero()) {
            var start=now.with(LocalTime.of(9,0));
            var end=start.plusHours(8);
            if (now.getDayOfWeek().getValue()>5 || !now.isBefore(end)) {
                now=start.plusDays(1);
                continue;
            }
            if (now.isBefore(start)) now=start;
            var span=Duration.between(now,end);
            if (span.compareTo(remaining)>0) span=remaining;
            now=now.plus(span);
            remaining=remaining.minus(span);
        }
        return now;
    }

    private Map<String,Object> execute(Review r,String op,Command b,String key) {
        var d=r.draft;
        var t=r.task;
        if (Set.of("checks","submit","reopen","withdraw").contains(op)) require(r.roles.contains("editor"),"E108");
        if (Set.of("claim","transfer","approve","return","revoke").contains(op))
            require(r.roles.contains("reviewer") && !r.editors.contains(r.actor) && t!=null
                    && !r.actor.equals(t.path("submitter").asString()),"E108");
        if (op.equals("publish")) require(r.roles.contains("publisher"),"E108");
        if (!Set.of("return","reopen","withdraw","revoke").contains(op)) {
            require(d.path("is_current").asBoolean(),"E107");
            require(!d.path("catalog").path("revoked").asBoolean(false),"E110");
        }
        if (op.equals("checks")) {
            require(r.state("draft"),"E107");
            Object proof=check(db,d,r.policy);
            UUID id=UUID.randomUUID();
            db.update("""
                INSERT INTO dp.mapping_check(id,draft_id,rev,content_hash,generation,evidence)
                VALUES(?,?,?,?,?,?::jsonb)
                """,id,r.id(),r.rev(),fingerprint(d),r.generation(),json.writeValueAsString(proof));
            return Map.of("report_id",id);
        }
        if (Set.of("approve","submit","publish").contains(op)) {
            var report=r.report;
            require(report!=null && report.get("id").asString().equals(Objects.toString(b.report_id))
                && report.path("rev").asLong()==r.rev() && b.content_hash.equals(report.get("content_hash").asString())
                && b.content_hash.equals(fingerprint(d)) && r.generation()==report.get("generation").asLong(),"E107");
        }
        if (op.equals("submit")) {
            require(r.state("draft"),"E107");
            require(r.report.path("evidence").path("warnings").isEmpty() || b.acknowledge,"W201");
            r.candidates.removeAll(r.editors);
            r.candidates.remove(r.actor);
            require(!r.candidates.isEmpty() && "SH-DEMO".equals(r.policy.path("calendar").asString()),"E114");
            UUID task=UUID.randomUUID();
            var now=ZonedDateTime.now(ZoneId.of("Asia/Shanghai"));
            int round=t==null?1:t.get("round_no").asInt()+1;
            db.update("""
                INSERT INTO dp.mapping_task(id,draft_id,round_no,report_id,submitter,status,due_at,remind_at)
                VALUES(?,?,?,?,?,'waiting',?,?)
                """,task,r.id(),round,b.report_id,r.actor,deadline(now,8).toOffsetDateTime(),deadline(now,6).toOffsetDateTime());
            db.update("UPDATE dp.mapping_draft SET state='in_review' WHERE id=?",r.id());
            for (String reviewer:r.candidates) notice(task,"review",reviewer);
            return Map.of("task_id",task,"round_no",round);
        }
        require(t!=null && r.taskId().equals(b.task_id) && b.round_no==t.get("round_no").asInt()
            && b.task_rev==t.get("task_rev").asLong(),"E107");
        String owner=t.path("owner_name").asString(""),submitter=t.get("submitter").asString();
        switch (op) {
            case "claim" -> {
                require(r.state("in_review") && r.status("waiting"),"E107");
                db.update("UPDATE dp.mapping_task SET status='claimed',owner_name=?,task_rev=task_rev+1 WHERE id=?",
                    r.actor,r.taskId());
            }
            case "transfer" -> {
                require(r.status("claimed") && owner.equals(r.actor),"E107");
                require(r.candidates.contains(b.recipient) && !r.editors.contains(b.recipient)
                    && !b.recipient.equals(r.actor) && !b.recipient.equals(submitter),"E108");
                require(!b.note.isBlank(),"REASON");
                db.update("UPDATE dp.mapping_task SET owner_name=?,task_rev=task_rev+1 WHERE id=?",b.recipient,r.taskId());
                notice(r.taskId(),"transfer",b.recipient);
            }
            case "return","approve","revoke" -> {
                require(owner.equals(r.actor),"E108");
                boolean revoke=op.equals("revoke"),approve=op.equals("approve");
                require(revoke?r.state("approved") && r.status("approved"):r.state("in_review") && r.status("claimed"),"E107");
                if (!approve) require(!b.note.isBlank() && (revoke || !b.issue.isBlank()),"REASON");
                String state=approve?"approved":"returned";
                db.update("""
                    UPDATE dp.mapping_task SET status=?,decision=?,issue=?,decided_at=now(),task_rev=task_rev+1 WHERE id=?
                    """,state,b.note,b.issue,r.taskId());
                db.update("UPDATE dp.mapping_draft SET state=? WHERE id=?",state,r.id());
                notice(r.taskId(),state,approve?"publisher":submitter);
            }
            case "withdraw","reopen" -> {
                boolean withdraw=op.equals("withdraw");
                require(withdraw?r.state("in_review") && submitter.equals(r.actor):r.state("returned"),"E107");
                require(!b.note.isBlank(),"REASON");
                if (withdraw) db.update("UPDATE dp.mapping_task SET status='withdrawn',task_rev=task_rev+1 WHERE id=?",r.taskId());
                db.update("""
                    INSERT INTO dp.mapping_revision(draft_id,rev,paths,substitutions,actor,action,request_id,idem,payload)
                    VALUES(?,?,?::jsonb,?::jsonb,?,?,?,?,?::jsonb)
                    """,r.id(),r.rev()+1,d.get("paths").toString(),d.get("substitutions").toString(),r.actor,
                    op,UUID.randomUUID(),key,json.writeValueAsString(Map.of("note",b.note)));
                db.update("UPDATE dp.mapping_draft SET state='draft',rev=rev+1 WHERE id=?",r.id());
            }
            case "publish" -> {
                require(r.state("approved") && r.status("approved") && !owner.isEmpty() && !r.editors.contains(owner)
                    && !owner.equals(submitter) && Objects.equals(b.base_id,d.get("base_id").asLong())
                    && Objects.equals(b.generation,r.generation()),"E107");
                return publish(r);
            }
            default -> throw new Failure(400,"Invalid operation");
        }
        return Map.of("task_id",r.taskId());
    }

    private Map<String,Object> publish(Review r) {
        var d=r.draft;
        require(db.update("UPDATE dp.product_version SET is_current=false WHERE id=? AND is_current",
            d.get("base_id").asLong())==1,"E107");
        Long version=db.queryForObject("""
            INSERT INTO dp.product_version(tenant,bu,model,version_code,snapshot_id,window_from,window_to,is_current)
            VALUES('T-DEMO','MBG',?,?,?,?::date,?::date,true) RETURNING id
            """,Long.class,r.scope,d.get("code").asString(),d.get("source_ref").asString(),
            d.get("window_from").asString(),d.get("window_to").asString());
        db.update("""
            INSERT INTO dp.product_path(version_id,sku,family,model_code,mtm,valid_from,valid_to,in_scope,color,memory,storage)
            SELECT ?,p.sku,parent->>'family',parent->>'model_code',p.mtm,p.valid_from,p.valid_to,true,
                attrs->>'color',(attrs->>'memory_gb')||' GB',(attrs->>'storage_gb')||' GB'
            FROM dp.mapping_draft d JOIN dp.mapping_revision r ON r.draft_id=d.id AND r.rev=d.rev
            CROSS JOIN LATERAL jsonb_to_recordset(r.paths) p(sku text,mtm text,valid_from date,valid_to date)
            CROSS JOIN LATERAL (SELECT d.catalog->'parents'->p.mtm AS parent,d.catalog->'attributes'->p.sku AS attrs) x
            WHERE d.id=?
            """,version,r.id());
        long generation=r.generation()+1;
        db.update("UPDATE dp.mapping_policy SET generation=? WHERE model=?",generation,r.scope);
        UUID event=UUID.randomUUID();
        var frozen=Map.of("paths",d.get("paths"),"substitutions",d.get("substitutions"),"catalog",d.get("catalog"),
            "source",d.get("source_ref"),"rev",r.rev(),"content_hash",r.report.get("content_hash"));
        db.update("""
            INSERT INTO dp.mapping_publication(event_id,version_id,task_id,model,generation,published_by,snapshot)
            VALUES(?,?,?,?,?,?,?::jsonb)
            """,event,version,r.taskId(),r.scope,generation,r.actor,json.writeValueAsString(frozen));
        db.update("UPDATE dp.mapping_task SET status='published',task_rev=task_rev+1 WHERE id=?",r.taskId());
        db.update("UPDATE dp.mapping_draft SET state='published' WHERE id=?",r.id());
        db.update("INSERT INTO dp.mapping_outbox(event_id,target) VALUES(?,'DP-05'),(?,'SP')",event,event);
        return Map.of("event_id",event,"generation",generation,"version_id",version);
    }
}

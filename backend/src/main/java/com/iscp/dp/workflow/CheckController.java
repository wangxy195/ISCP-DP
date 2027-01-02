package com.iscp.dp.workflow;

import java.util.*;
import java.util.function.Supplier;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.*;

@Transactional
public abstract class CheckController extends PublishedController {
    private final String defaultSource,label;
    private final Supplier<PlanningRules> rules;

    protected CheckController(JdbcTemplate db,String feature,String prefix,String filters,String consumer,String fields,
                              String defaultSource,String label,Supplier<PlanningRules> rules) {
        super(db,feature,prefix,filters,consumer,fields);
        this.defaultSource=defaultSource;
        this.label=label;
        this.rules=rules;
    }

    @PostMapping("/preview")
    public ResponseEntity<?> preview(@RequestHeader("X-Demo-Actor") String actor,@RequestBody ObjectNode body) {
        if (!Set.of("scope_id","region","source_id","rule_set","line").containsAll(body.propertyNames())
                || !"DEMO-01".equals(body.has("rule_set")?body.path("rule_set").asString(""):"DEMO-01")) return invalid();
        var id=body.path("source_id").asString(defaultSource).strip();
        if (!validCode(id)) return invalid();
        ObjectNode line;
        try { line=input.normalize(body.path("line")); }
        catch (IllegalArgumentException ex) { return invalid(); }
        return read(body.path("scope_id").asString(""),body.path("region").asString("CN-E"),actor,"POST.preview","",c -> {
            require(c.grant().metrics() && c.grant().reviewer());
            PlanningSource source;
            try { source=new PlanningSource.Reader(db,c.scope()).get(c.region(),id); }
            catch (NoSuchElementException ex) { throw new Denied(404,"Not Found"); }
            ensure(source.valid(),"E105");
            var data=rules.get().evaluate(db,feature,c.scope(),c.region(),source,JSON.createArrayNode().add(line),true,JSON.createArrayNode());
            var row=(ObjectNode)data.get("rows").get(0);
            if (truth(row,"code")) {
                if (prefix.isEmpty()) ensure(false,row.get("code").asString(),"field",row.get("field"),"row",row.get("row"));
                ensure(false,row.get("code").asString(),"field",row.get("field"),"row",row.get("row"),"evidence",row);
            }
            return row.put("field",label).put("request_id",UUID.randomUUID().toString());
        });
    }

    @Override protected ObjectNode execute(Context c,String op,int rev,ObjectNode body,UUID request) {
        if ("save".equals(op) && body.path("incremental").asBoolean(false)) {
            ensure(body.hasNonNull("lines") && !body.get("lines").isEmpty(),"E102");
            var combined=JSON.createArrayNode();
            if(body.hasNonNull("version_id")) {
                combined.addAll((ArrayNode)version(c,UUID.fromString(body.get("version_id").asString())).path("doc").get("lines"));
            } else {
                var prior=db.queryForList("""
                    SELECT (v.doc->'lines')::text FROM dp.sale_event e JOIN dp.sale_version v ON v.id=e.version_id
                    WHERE e.model=? AND e.region=? ORDER BY e.generation DESC LIMIT 1
                    """,String.class,c.scope(),c.region());
                if(!prior.isEmpty()) combined.addAll((ArrayNode)JSON.readTree(prior.getFirst()));
            }
            var seen=new HashSet<JsonNode>();
            combined.forEach(seen::add);
            for(var line:body.get("lines")) if(seen.add(line)) combined.add(line);
            ensure(combined.size()<=10000,"E109");
            body=body.deepCopy();
            body.set("lines",combined);
        }
        return super.execute(c,op,rev,body,request);
    }

    public String namespace() { return prefix; }

    public void complete(ObjectNode v) {
        String scope=v.get("model").asString(),region=v.get("region").asString();
        var doc=(ObjectNode)v.get("doc");
        UUID job=UUID.fromString(doc.get("job").asString());
        var evaluator=rules.get();
        ObjectNode report;
        try {
            var grant=grant(scope,region,doc.get("requested_by").asString());
            require(grant.metrics() && grant.roles().contains("editor"));
            var source=new PlanningSource.Reader(db,scope).get(region,v.get("source_id").asString());
            ensure(source.valid() && source.hash().equals(doc.get("source_hash").asString()),"E105");
            JsonNode prior=JSON.createArrayNode();
            if (Set.of("submission:","template:","freeze:","boxload:","largebidload:","largebid:","opportunity:","attainment:","ledger:","cleaning:","linkage:","lifecycle:","sourcing:","independent:").contains(prefix)) {
                var old=db.queryForList("""
                    SELECT (c.evidence->'rows')::text FROM dp.sale_event e JOIN dp.sale_check c
                    ON c.id=(e.payload->>'report_id')::uuid WHERE e.model=? AND e.region=? AND e.generation=?
                    """,String.class,scope,region,doc.get("base").asInt());
                if (!old.isEmpty()) prior=JSON.readTree(old.getFirst());
            }
            report=evaluator.evaluate(db,feature,scope,region,source,(ArrayNode)doc.get("lines"),false,prior);
        } catch (Denied | NoSuchElementException ex) {
            Object detail=ex instanceof Denied d && d.detail instanceof Map<?,?>?d.detail:Map.of("code","E101");
            report=PlanningRules.obj("rows",List.of(),"errors",1,"checked",0,"passed",0,"rate",null,"banned",null,"failure",detail);
        }
        doc.set("report_id",doc.remove("job"));
        report.set("version_id",v.get("id"));
        report.set("rev",v.get("rev"));
        boolean ready=report.get("checked").asInt()>0 && report.get("errors").asInt()==0;
        if (ready) evaluator.observe(job);
        db.update("INSERT INTO dp.sale_check(id,version_id,rev,evidence) VALUES(?,?::uuid,?,?::jsonb)",
            job,v.get("id").asString(),v.get("rev").asInt(),report.toString());
        for (var item:report.path("escalations")) db.update("INSERT INTO dp.sale_notice(task,kind) VALUES(?,?) ON CONFLICT DO NOTHING",
            job.toString(),"vacancy:"+item.get("target").asString());
        v.put("state",ready?"READY":"DRAFT");
        persist(v);
    }
}

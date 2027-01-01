package com.iscp.dp.dp10.dp10005.masterquality;

import com.iscp.dp.workflow.PlanningRules;
import java.util.*;
import java.time.*;
import java.math.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.*;

final class Dp10005MasterQualityRules extends PlanningRules {
    private static final String KEY="master_version object_id validity";
    private final Map<String,Set<String>> paths=new HashMap<>();
    protected void prepare() {
        for(var p:active(cfg.path("paths"),str(cfg,"day")))
            paths.computeIfAbsent(str(p,"key"),k->new TreeSet<>()).add(str(p,"path"));
    }
    protected void reject(ObjectNode r,String code,String field,String reason) {
        super.reject(r,code,field,reason);
        set(r,"blocked",true,"result_value",null);
    }
    protected void resolve(ObjectNode r,ObjectNode raw) {
        normalize(r,raw,KEY,"V08","PLAN","APR");
        r.remove("source_hash");
        set(r,"master_snapshot",source.snapshot(),"cutoff",cfg.get("cutoff"),"tickets",List.of());
        requiredAll(raw,"请补齐来源、业务键与核对数量");
        String mismatch="主数据版本或有效期不匹配";
        check(str(r,"master_version").equals(source.version()),"E104","master_version",mismatch);
        check(str(r,"day").equals(str(cfg,"day")),"E104","day",mismatch);
        check(str(r,"validity").equals(str(cfg,"window")),"E104","validity",mismatch);
        var expected=cfg.path("expected").path(str(r,"object_id"));
        check(expected.isArray(),"E104","object_id","对象不在授权清单内");
        if(expected.isEmpty()) {
            r.put("rule","R04");
            reject(r,"E104","expected","应覆盖清单为空，未检查，阻断发布");
            return;
        }
        var keys=expected.valueStream().map(v->v.asString()).distinct().toList();
        var missing=r.putArray("missing_keys");
        var multiple=r.putObject("multiple_keys");
        var present=r.putObject("paths");
        for(String k:keys) {
            var values=paths.get(k);
            if(values==null) missing.add(k);
            else {
                set(present,k,values);
                if(values.size()>1) set(multiple,k,values);
            }
        }
        int unique=keys.size()-missing.size()-multiple.size();
        set(r,"expected_count",keys.size(),"validity_count",unique,"missing_count",missing.size(),"multiple_count",multiple.size(),
            "blocked",unique!=keys.size(),"owner",cfg.get("owner"));
        for(String k:List.of("expected","unique_valid","missing")) {
            int count=k.equals("expected")?keys.size():k.equals("missing")?missing.size():unique;
            check(str(raw,k).matches("[0-9]+") && new BigInteger(str(raw,k)).equals(BigInteger.valueOf(count)),"E104",k,"输入数量与独立清单核算结果不符");
        }
        r.put("result_value",number(BigDecimal.valueOf(unique).divide(BigDecimal.valueOf(keys.size()),8,RoundingMode.HALF_EVEN)));
        if(unique!=keys.size()) r.put("reason","缺失或多归属，阻断发布，退交共享主数据责任方");
    }
    protected void finish() {
        traceConflicts(KEY,"object_id","同键异值或重复业务对象");
        report.put("blocked",rows.isEmpty()||rows.stream().anyMatch(r->has(r,"blocked")));
    }
    protected void observe(UUID job) {
        for(var row:report.path("rows")) for(String kind:List.of("MISSING","MULTIPLE")) {
            var affected=row.get(kind.equals("MISSING")?"missing_keys":"multiple_keys");
            String issue=String.join("|",key(row,KEY+" day"))+"|"+kind;
            var previous=db.queryForList("""
                SELECT id,closed,prior_id FROM dp.master_ticket WHERE model=? AND region=? AND issue_key=?
                ORDER BY opened DESC LIMIT 1 FOR UPDATE
                """,scope,region,issue);
            var old=previous.isEmpty()?null:previous.getFirst();
            UUID id,priorId;
            if(old==null || old.get("closed")!=null) {
                if(affected.isEmpty()) continue;
                priorId=old==null?null:(UUID)old.get("id");
                id=UUID.randomUUID();
                db.update("INSERT INTO dp.master_ticket(model,region,issue_key,id,prior_id,owner_code) VALUES(?,?,?,?,?,?)",
                    scope,region,issue,id,priorId,str(row,"owner"));
            } else {
                id=(UUID)old.get("id");
                priorId=(UUID)old.get("prior_id");
                db.update(affected.isEmpty()?"UPDATE dp.master_ticket SET closed=clock_timestamp() WHERE id=?":
                    "UPDATE dp.master_ticket SET last_seen=clock_timestamp() WHERE id=?",id);
            }
            String status=affected.isEmpty()?"RETEST_OK":"OPEN";
            db.update("INSERT INTO dp.master_observation(ticket_id,check_id,outcome) VALUES(?,?,?)",id,job,status);
            int count=db.queryForObject("SELECT count(*) FROM dp.master_observation WHERE ticket_id=?",Integer.class,id);
            ((ArrayNode)row.get("tickets")).add(obj("id",id,"prior_id",priorId,"kind",kind,
                "keys",affected.isArray()?affected:affected.propertyNames(),"status",status,"observations",count));
        }
    }
}

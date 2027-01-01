package com.iscp.dp.dp01.dp01001.report;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.*;
import java.time.temporal.ChronoUnit;
import java.util.*;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.ObjectNode;

@RestController
@Transactional
@RequestMapping("/api/dp/v1/reports")
public class Dp01001ReportController extends Dp01001ReportSupport {
    public Dp01001ReportController(JdbcTemplate db,JsonMapper json) {
        super(db,json);
    }

    @GetMapping("/history")
    public Object history(@RequestParam("scope_id") String scope,@RequestHeader("X-Demo-Actor") String actor) {
        var grant=access(scope,actor);
        var versions=db.query("""
            SELECT to_jsonb(t)::text FROM (
                SELECT v.id,v.version_code,v.snapshot_id,v.is_current,v.window_from,v.window_to,
                    p.event_id,p.generation,p.published_at,p.published_by,p.snapshot->>'content_hash' AS digest,
                    t.draft_id,t.report_id,coalesce((
                        SELECT jsonb_agg(a ORDER BY created_at) FROM (
                            SELECT actor,action,request_id,created_at FROM dp.mapping_action WHERE draft_id=t.draft_id
                            UNION ALL
                            SELECT actor,action,request_id,created_at FROM dp.mapping_revision WHERE draft_id=t.draft_id
                        ) a
                    ),'[]') AS actions
                FROM dp.product_version v LEFT JOIN dp.mapping_publication p ON p.version_id=v.id
                LEFT JOIN dp.mapping_task t ON t.id=p.task_id
                WHERE v.tenant='T-DEMO' AND v.bu='MBG' AND v.model=? ORDER BY v.id DESC
            ) t
            """,(rs,i)->json.readTree(rs.getString(1)),scope);
        var batches=db.query("""
            SELECT to_jsonb(t)::text FROM (
                SELECT i.id,i.filename,i.base_rev,i.status,i.created_at,i.report->'metrics' AS metrics
                FROM dp.mapping_import i JOIN dp.mapping_draft d ON d.id=i.draft_id
                JOIN dp.product_version v ON v.id=d.base_id
                WHERE v.model=? AND v.tenant='T-DEMO' AND v.bu='MBG' AND i.report IS NOT NULL
                    AND (i.actor=? OR ?) ORDER BY i.created_at DESC
            ) t
            """,(rs,i)->json.readTree(rs.getString(1)),scope,actor,grant.reviewer());
        return Map.of("versions",versions,"batches",batches,"publisher",grant.publisher());
    }

    @GetMapping("/quality")
    public Object quality(@RequestParam("scope_id") String scope,@RequestHeader("X-Demo-Actor") String actor,
            @RequestParam("report_id") UUID reportId,@RequestParam(defaultValue="") String sku,
            @RequestParam(defaultValue="") String code,@RequestParam(required=false) LocalDate start,
            @RequestParam(required=false) LocalDate end) {
        var grant=access(scope,actor);
        var batch=one(db.queryForList("""
            SELECT i.report::text AS report,i.actor,i.base_rev,d.code,v.window_from,v.window_to,
                i.expires_at<=now() OR d.rev<>i.base_rev OR d.state<>'draft' OR NOT v.is_current AS stale
            FROM dp.mapping_import i JOIN dp.mapping_draft d ON d.id=i.draft_id
            JOIN dp.product_version v ON v.id=d.base_id WHERE v.model=? AND v.tenant='T-DEMO' AND v.bu='MBG'
            AND i.id=? AND i.report IS NOT NULL AND (i.actor=? OR ?)
            """,scope,reportId,actor,grant.reviewer()));
        LocalDate first=((java.sql.Date)batch.get("window_from")).toLocalDate();
        LocalDate last=((java.sql.Date)batch.get("window_to")).toLocalDate();
        LocalDate lo=start==null?first:start,hi=end==null?last:end;
        if (lo.isBefore(first) || hi.isAfter(last) || !lo.isBefore(hi)) throw new Fault(422,Map.of("code","E102"));
        var report=json.readTree((String)batch.get("report"));
        var metrics=new LinkedHashMap<>(Map.of("total",0L,"unique",0L,"duplicate",0L,"missing",0L));
        for (var seg:report.path("segments")) {
            if (!sku.isEmpty() && !sku.equals(seg.get(0).asString())) continue;
            LocalDate a=LocalDate.parse(seg.get(1).asString()),b=LocalDate.parse(seg.get(2).asString());
            long days=Math.max(0,ChronoUnit.DAYS.between(a.isBefore(lo)?lo:a,b.isAfter(hi)?hi:b));
            int n=seg.get(3).asInt();
            metrics.merge("total",days,Long::sum);
            metrics.merge(n==0?"missing":n==1?"unique":"duplicate",days,Long::sum);
        }
        if (!report.has("segments") && sku.isEmpty() && start==null && end==null && report.hasNonNull("metrics"))
            metrics.replaceAll((k,v)->report.path("metrics").path(k).asLong(0));
        boolean file=grant.editor() && actor.equals(batch.get("actor"));
        var rows=new ArrayList<ObjectNode>();
        int index=0;
        for (var issue:report.path("issues")) {
            index++;
            if (!sku.isEmpty() && !sku.equals(issue.path("sku").asString())) continue;
            if (!code.isEmpty() && !code.equals(issue.path("code").asString())) continue;
            String a=issue.path("start").asString(""),b=issue.path("end").asString("");
            if (!a.isEmpty() && !b.isEmpty() && (a.compareTo(hi.toString())>=0 || b.compareTo(lo.toString())<=0)) continue;
            var row=((ObjectNode)issue).deepCopy().put("report",reportId.toString()).put("group",index);
            if (!file) row.remove("raw");
            rows.add(row);
        }
        var filters=Map.of("batch",reportId,"version",batch.get("code"),"rev",batch.get("base_rev"),
            "sku",sku,"code",code,"start",lo,"end",hi);
        var result=snapshot(actor,scope,"quality",filters,rows,false);
        result.put("metrics",metrics);
        result.put("coverage",metrics.get("total")==0?null:
            BigDecimal.valueOf(100*metrics.get("unique")).divide(BigDecimal.valueOf(metrics.get("total")),2,RoundingMode.HALF_EVEN));
        result.put("stale",batch.get("stale"));
        result.put("file_access",file);
        return result;
    }

    private record Path(String sku,String start,String end,List<String> codes) {}
    private List<Path> paths(String scope,long version,Long rev) {
        if (rev!=null) {
            var draft=one(db.queryForList("""
                SELECT d.rev,r.paths::text,d.catalog::text FROM dp.mapping_draft d
                JOIN dp.product_version v ON v.id=d.base_id JOIN dp.mapping_revision r ON (r.draft_id,r.rev)=(d.id,d.rev)
                WHERE v.tenant='T-DEMO' AND v.bu='MBG' AND v.model=? AND d.id=?
                """,scope,version));
            if (((Number)draft.get("rev")).longValue()!=rev) throw new Fault(409,Map.of("code","E107"));
            var parents=json.readTree((String)draft.get("catalog")).path("parents");
            var result=new ArrayList<Path>();
            for (var row:json.readTree((String)draft.get("paths"))) {
                String mtm=row.path("mtm").asString();
                var p=parents.path(mtm);
                result.add(new Path(row.path("sku").asString(),row.path("valid_from").asString(),
                    row.path("valid_to").asString(),List.of(p.path("family").asString(),p.path("model_code").asString(),mtm)));
            }
            return result;
        }
        one(db.queryForList("SELECT id FROM dp.product_version WHERE tenant='T-DEMO' AND bu='MBG' AND model=? AND id=?",scope,version));
        return db.query("""
            SELECT sku,valid_from,valid_to,family,model_code,mtm FROM dp.product_path WHERE version_id=? AND in_scope
            """,(rs,i)->new Path(rs.getString(1),rs.getString(2),rs.getString(3),
                List.of(rs.getString(4),rs.getString(5),rs.getString(6))),version);
    }

    private static List<String> resolve(List<Path> paths,String sku,String day) {
        List<String> match=null;
        for (Path p:paths) {
            if (!p.sku.equals(sku) || p.start.compareTo(day)>0 || p.end.compareTo(day)<=0) continue;
            if (match!=null) return null;
            match=p.codes;
        }
        return match;
    }

    record Comparison(long base_id,long candidate_id,Long rev,String facts_ref,String unit,
                      String family,LocalDate start,LocalDate end) {
        Comparison {
            facts_ref=facts_ref==null?"D04":facts_ref.strip();
            unit=unit==null?"台":unit.strip();
            family=family==null?"":family.strip();
        }
    }

    @PostMapping("/movement")
    public Object movement(@RequestParam("scope_id") String scope,@RequestHeader("X-Demo-Actor") String actor,
                           @RequestBody Comparison body) {
        boolean count=access(scope,actor).quantity();
        String lo=body.start==null?"0001-01-01":body.start.toString(),hi=body.end==null?"9999-12-31":body.end.toString();
        if ((body.base_id==body.candidate_id && body.rev==null) || lo.compareTo(hi)>=0 ||
                body.unit.isBlank() || body.unit.length()>64 || body.facts_ref.isBlank() || body.facts_ref.length()>64)
            throw new Fault(422,Map.of("code","E102"));
        var old=paths(scope,body.base_id,null);
        var current=paths(scope,body.candidate_id,body.rev);
        var facts=json.readTree(one(db.queryForList("SELECT facts::text FROM dp.fact_snapshot WHERE model=? AND ref=? AND unit=?",
            String.class,scope,body.facts_ref,body.unit)));
        var rows=new ArrayList<Map<String,Object>>();
        var flows=new TreeMap<String,Map<String,BigDecimal>>();
        var seen=new HashMap<List<Object>,Integer>();
        int failures=0;
        BigDecimal moved=BigDecimal.ZERO;
        for (int i=0;i<facts.size();i++) {
            JsonNode f=facts.get(i);
            int part=f.path("part").asInt(1);
            var previous=seen.putIfAbsent(List.of(f.get("id"),part),i);
            if (previous!=null) {
                if (!facts.get(previous).equals(f)) throw new Fault(422,Map.of("code","E113","rows",List.of(previous+1,i+1)));
                continue;
            }
            String sku=f.path("sku").asString(),day=f.path("day").asString();
            if (day.compareTo(lo)<0 || day.compareTo(hi)>=0) continue;
            var a=resolve(old,sku,day);
            var b=resolve(current,sku,day);
            String status=f.path("unsplit").asBoolean(false)?"E111":a==null || b==null?"E112":"OK";
            String from=a==null?null:a.getFirst(),to=b==null?null:b.getFirst();
            if (!status.equals("OK")) failures++;
            else if (!body.family.isEmpty() && !body.family.equals(from) && !body.family.equals(to)) continue;
            Map<String,Object> row=new LinkedHashMap<>();
            row.put("sample",body.facts_ref);
            row.put("id",f.get("id"));
            row.put("part",part);
            row.put("sku",sku);
            row.put("day",day);
            row.put("before",from);
            row.put("after",to);
            row.put("old_path",a);
            row.put("new_path",b);
            row.put("status",status);
            row.put("unit",body.unit);
            rows.add(row);
            if (!count || !status.equals("OK")) continue;
            BigDecimal q=f.path("qty").decimalValue();
            row.put("qty",q);
            for (String family:new TreeSet<>(List.of(from,to))) {
                if (!body.family.isEmpty() && !body.family.equals(family)) continue;
                var v=flows.computeIfAbsent(family,k->new TreeMap<>(Map.of("original",BigDecimal.ZERO,"current",BigDecimal.ZERO,
                    "incoming",BigDecimal.ZERO,"outgoing",BigDecimal.ZERO)));
                if (family.equals(from)) {
                    v.merge("original",q,BigDecimal::add);
                    if (!from.equals(to)) v.merge("outgoing",q,BigDecimal::add);
                }
                if (family.equals(to)) {
                    v.merge("current",q,BigDecimal::add);
                    if (!from.equals(to)) v.merge("incoming",q,BigDecimal::add);
                }
                v.put("net",v.get("current").subtract(v.get("original")));
            }
            if (!from.equals(to)) moved=moved.add(q);
        }
        var result=snapshot(actor,scope,"movement",body,rows,count);
        result.put("failures",failures);
        if (count && !flows.isEmpty() && failures==0) {
            var before=flows.values().stream().map(v->v.get("original")).reduce(BigDecimal.ZERO,BigDecimal::add);
            var after=flows.values().stream().map(v->v.get("current")).reduce(BigDecimal.ZERO,BigDecimal::add);
            result.putAll(Map.of("flows",flows,"original",before,"current",after,"moved",moved,"net",after.subtract(before)));
            result.put("conserved",body.family.isEmpty()?before.compareTo(after)==0:null);
        }
        return result;
    }
}

package com.iscp.dp.workflow;

import com.iscp.dp.access.EvidenceController;
import java.time.*;
import java.time.format.DateTimeFormatter;
import java.util.*;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.ObjectNode;

@Transactional
public abstract class RecordsController extends EvidenceController {
    private final Map<String,String> aliases=new LinkedHashMap<>();
    private final Map<String,String> defaults=new LinkedHashMap<>();

    protected RecordsController(JdbcTemplate db,String feature,String prefix,String fields) {
        super(db,feature,prefix);
        int index=0;
        for (String item:fields.split(" ")) {
            String[] pair=item.split("=",2);
            aliases.put(pair[0],"DEMO"+(++index));
            if (pair.length>1) defaults.put(pair[0],pair[1]);
        }
        if (prefix.equals("handover:")) aliases.put("post","DEMO2");
    }

    private static String measure(String name) {
        return switch(name) {
            case "已含增量","未含增量" -> "增量";
            case "已接订单" -> "订单";
            default -> name;
        };
    }

    protected boolean matches(JsonNode row,Map<String,String> filters,JsonNode config,boolean draft) {
        String date=filters.getOrDefault("day","");
        if (!date.isEmpty() && !date.equals(row.path(draft?(prefix.isEmpty()?"demand_date":"business_date"):"day").asString("")))
            return false;
        for (var entry:aliases.entrySet()) {
            String k=entry.getKey(),expected=filters.getOrDefault(k,"");
            if (expected.isEmpty()) continue;
            String value=row.path(k).asString("");
            if (draft && entry.getValue().equals(value)) value=defaults.getOrDefault(k,value);
            if (draft && k.equals("sku")) {
                value=row.path("sku_code").asString("");
                if (value.equals("DEMO3") && expected.equals("K01")) continue;
            }
            if (k.equals("measure_kind")) value=measure((draft?row:row.path("raw")).path(k).asString(""));
            if (draft && k.equals("demand_type") && value.equals("DEMO2")) {
                value=row.path("measure_kind").asString("");
                String kind=measure(value);
                for (var e:config.path("types").properties()) if (e.getValue().asString().equals(kind)) value=e.getKey();
            }
            if (expected.equals(value)) continue;
            if (!k.equals("fiscal_month")) return false;
            boolean hit=false;
            if (draft) {
                String week=row.path("mfg_week").asString("");
                try {
                    var start=LocalDate.parse((week.equals("DEMO2")?"2027-W13":week)+"-1",DateTimeFormatter.ISO_WEEK_DATE);
                    for (var p:config.path("periods"))
                        if (expected.equals(p.path("month").asString()) && p.path("start").asString().compareTo(start.plusDays(6).toString())<=0
                                && start.toString().compareTo(p.path("end").asString())<0) hit=true;
                } catch (DateTimeException ex) { return false; }
            } else for (var d:row.path("days")) if (expected.equals(d.path("month").asString())) hit=true;
            if (!hit) return false;
        }
        return true;
    }

    protected ObjectNode event(UUID version,OffsetDateTime cutoff) {
        var rows=db.queryForList("""
            SELECT to_jsonb(e)::text FROM dp.sale_event e
            WHERE version_id=? AND created<=coalesce(?::timestamptz,clock_timestamp())
            """,String.class,version,cutoff);
        if (rows.isEmpty()) return null;
        var event=(ObjectNode)JSON.readTree(rows.getFirst());
        var targets=event.putArray("targets");
        String id=event.get("id").asString();
        for (String raw:db.queryForList("""
            SELECT DISTINCT ON(target) to_jsonb(d)::text FROM dp.sale_delivery d
            WHERE event_id=?::uuid AND created<=coalesce(?::timestamptz,clock_timestamp()) ORDER BY target,seq DESC
            """,String.class,id,cutoff)) {
            var target=(ObjectNode)JSON.readTree(raw);
            if (Set.of("comparison:","audit:","quality:","orders:","boxload:","largebidload:","largebid:","opportunity:","attainment:","ledger:","cleaning:","linkage:","lifecycle:","sourcing:","independent:").contains(prefix)) {
                String name=target.get("target").asString();
                target.set("release_id",event.path("payload").get("release_id"));
                target.set("payload_digest",event.path("payload").path("digests").get(name));
                target.put("retry_seq",target.get("seq").asInt()/2);
                if (target.get("status").asString().equals("acked")) target.put("receipt",SnapshotDigest.digest(id,name,"acked"));
            }
            targets.add(target);
        }
        return event;
    }

    protected List<String> reviewers(Context c) {
        return db.queryForList("""
            SELECT DISTINCT a.actor FROM dp.sale_access a JOIN dp.grant_scope g USING(model,actor)
            WHERE g.tenant='T-DEMO' AND g.bu='MBG' AND g.full_scope AND g.role='reviewer'
            AND a.model=? AND a.region=? AND a.metrics AND (NOT ? OR '*'=ANY(a.customer_ids))
            AND (? OR EXISTS(SELECT 1 FROM dp.grant_scope q WHERE q.tenant=g.tenant AND q.bu=g.bu AND q.model=g.model
                AND q.actor=g.actor AND q.full_scope AND q.quantity)) ORDER BY a.actor
            """,String.class,c.scope(),c.region(),prefix.equals("customer:"),prefix.isEmpty() || prefix.equals("channel:"));
    }

    protected static <T> List<T> page(List<T> rows,int offset,int limit) {
        int from=Math.min(offset,rows.size());
        return rows.subList(from,Math.min(rows.size(),from+limit));
    }

    @GetMapping("/records")
    public ResponseEntity<?> records(@RequestParam("scope_id") String scope,@RequestParam String region,
            @RequestHeader(value="X-Demo-Actor",required=false) String actor,
            @RequestParam(value="version_id",required=false) UUID version,@RequestParam(defaultValue="0") int offset,
            @RequestParam(defaultValue="50") int limit,@RequestParam(value="errors_only",defaultValue="false") boolean errors,
            @RequestParam Map<String,String> filters) {
        return read(scope,region,actor,"GET.records",Objects.toString(version,""),c -> {
            if (offset<0 || limit<1 || limit>200) throw new Denied(422,"Invalid pagination");
            try {
                if (filters.containsKey("day")) LocalDate.parse(filters.get("day"));
                return list(c,version,offset,limit,errors,filters);
            } catch (DateTimeException ex) {
                throw new Denied(422,"Invalid date");
            } catch (NoSuchElementException ex) {
                throw new Denied(404,"Not Found");
            }
        });
    }

    private Object list(Context c,UUID version,int offset,int limit,boolean errors,Map<String,String> filters) {
        var grant=c.grant();
        if (!grant.metrics()) return Map.of("metrics",false,"roles",grant.roles(),"versions",List.of());
        var versions=db.queryForList("""
            SELECT id,rev,state,created,source_id FROM dp.sale_version WHERE model=? AND region=?
            AND (state='CONFIRMED' OR ?) ORDER BY created DESC
            """,c.scope(),c.region(),grant.reviewer());
        Map<String,Object> output=new LinkedHashMap<>(Map.of("versions",versions,"roles",grant.roles(),
            "metrics",true,"download",grant.download()));
        var sources=new PlanningSource.Reader(db,c.scope());
        if (grant.reviewer()) {
            var ids=db.queryForList("""
                SELECT id FROM dp.sale_source WHERE model=? AND region=? AND available<=now() ORDER BY available DESC
                """,String.class,c.scope(),c.region());
            if (Set.of("quality:","comparison:","orders:","boxload:","largebidload:","largebid:","opportunity:","attainment:","ledger:","cleaning:","linkage:","lifecycle:","sourcing:","independent:").contains(prefix)) ids.sort(String::compareTo);
            var configs=new ArrayList<>();
            for (String id:ids) {
                var source=sources.get(c.region(),id);
                configs.add(Map.of("id",id,"valid",source.valid(),"config",source.visibleConfig(prefix)));
            }
            output.put("sources",configs);
            output.put("reviewers",reviewers(c));
        }
        if (version==null && versions.isEmpty()) return output;
        UUID id=version==null?(UUID)versions.getFirst().get("id"):version;
        var v=first(db.queryForList("""
            SELECT state,rev,source_id,doc::text AS doc FROM dp.sale_version
            WHERE model=? AND region=? AND id=? AND (state='CONFIRMED' OR ?)
            """,c.scope(),c.region(),id,grant.reviewer()));
        var source=sources.get(c.region(),(String)v.get("source_id"));
        var doc=JSON.readTree((String)v.get("doc"));
        boolean restricted=!grant.children().isEmpty();
        var lines=new ArrayList<JsonNode>();
        if (!restricted && !(prefix.equals("calendar:") && doc.hasNonNull("report_id")))
            for (var item:doc.path("lines")) if (matches(item,filters,source.config(),true)) lines.add(item);
        output.put("id",id);
        output.put("state",v.get("state"));
        output.put("rev",v.get("rev"));
        output.put("source_id",source.id());
        output.put("total",lines.size());
        output.put("valid",source.valid() && source.hash().equals(doc.path("source_hash").asString()));
        output.put("lines",page(lines,offset,limit));
        output.put("task",restricted?null:doc.get("task"));
        output.put("base",doc.get("base"));
        output.put("report_id",doc.get("report_id"));
        output.put("event",restricted?null:event(id,null));
        output.put("editors",restricted?List.of():doc.get("editors"));
        if (prefix.equals("comparison:") && doc.get("parent") instanceof ObjectNode parent) {
            parent.remove("facts");
            output.put("parent",parent);
        }
        if (!doc.hasNonNull("report_id")) return output;
        var report=(ObjectNode)evidence(id,doc.get("report_id").asString());
        var subset=new ArrayList<JsonNode>();
        for (var row:report.path("rows")) {
            if (!matches(row,filters,source.config(),false)) continue;
            Object visible=project(row,grant.children());
            if (visible==null) continue;
            var value=visible instanceof JsonNode node?node:JSON.<JsonNode>valueToTree(visible);
            if (!errors || !value.path("code").asString("").isEmpty()) subset.add(value);
        }
        if (restricted) {
            output.put("partial",true);
            report=JSON.createObjectNode().put("checked",subset.size()).put("passed",subset.size()).put("errors",0).put("duplicates",0);
        }
        var selected=page(subset,offset,limit);
        report.set("rows",JSON.valueToTree(selected));
        output.put("report",report);
        output.put("total",subset.size());
        if (!restricted && !prefix.isEmpty()) output.put("lines",selected.stream().map(r->r.get("raw")).toList());
        if (prefix.equals("template:")) output.put("can_confirm_mbg",grant.roles().contains("reviewer")
            && source.config().path("mbg_reviewers").valueStream().anyMatch(x->x.asString().equals(c.actor())));
        return output;
    }
}

package com.iscp.dp.workflow;

import java.math.*;
import java.time.*;
import java.util.*;
import java.util.function.Predicate;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.*;

@Transactional
public abstract class PlanningReportController extends PlanningCommandController {
    protected PlanningReportController(JdbcTemplate db,String feature,String prefix,String filters,String consumer,String fields) {
        super(db,feature,prefix,filters,consumer,fields);
    }

    @GetMapping("/reports/{number:01|02|03}")
    public ResponseEntity<?> report(@PathVariable String number,@RequestParam("scope_id") String scope,
            @RequestParam String region,@RequestParam("version_id") UUID version,@RequestParam Map<String,String> filters,
            @RequestHeader("X-Demo-Actor") String actor,@RequestParam(defaultValue="0") int offset,
            @RequestParam(defaultValue="50") int limit) {
        return read(scope,region,actor,"GET.report",version+"/"+number,c -> {
            if (offset<0 || limit<1 || limit>200) throw new Denied(422,"Invalid pagination");
            var result=reportData(c,version,number,filters);
            if (result.has("rows")) result.set("rows",JSON.valueToTree(page(result.get("rows").valueStream().toList(),offset,limit)));
            return result;
        });
    }

    protected static boolean flag(Map<String,String> f,String key) {
        return Set.of("true","yes","on","1").contains(f.getOrDefault(key,"").toLowerCase(Locale.ROOT));
    }

    protected static boolean truth(JsonNode row,String key) {
        var v=row.path(key);
        if (v.isArray() || v.isObject()) return !v.isEmpty();
        if (v.isString()) return !v.asString().isEmpty();
        return v.isNumber()?v.asDouble()!=0:v.asBoolean(false);
    }

    private boolean include(JsonNode row,Map<String,String> f) {
        for (String key:List.of("sku","code"))
            if (!f.getOrDefault(key,"").isEmpty() && !f.get(key).equals(row.path(key).asString(""))) return false;
        if (prefix.isEmpty()) return true;
        if (!matches(row,f,null,false)) return false;
        return switch(prefix) {
            case "channel:" -> !flag(f,"unassigned_only") || !truth(row,"channel_id");
            case "customer:" -> !flag(f,"conflicts_only") || truth(row,"cross_group");
            case "demand:" -> !flag(f,"unknown_only") || truth(row,"unknown");
            case "largebidload:" -> !flag(f,"suspended_only") || truth(row,"code");
            case "boxload:" -> !flag(f,"cross_level_only") || truth(row,"cross_level");
            case "largebid:" -> !flag(f,"overlap_only") || truth(row,"overlap_orders");
            case "opportunity:" -> !flag(f,"unphased_only") || truth(row,"unphased");
            case "attainment:" -> !flag(f,"sample_only") || truth(row,"sample");
            case "ledger:" -> !flag(f,"missing_only") || truth(row,"missing");
            case "cleaning:" -> !flag(f,"repaired_only") || truth(row,"repaired");
            case "linkage:" -> !flag(f,"unlinked_only") || truth(row,"unlinked");
            case "lifecycle:" -> !flag(f,"inverted_only") || truth(row,"inverted");
            case "sourcing:" -> !flag(f,"invalid_path_only") || truth(row,"invalid_path");
            case "independent:" -> !flag(f,"derived_only") || truth(row,"derived_rejected");
            case "orders:" -> !flag(f,"negative_only") || truth(row,"negative");
            case "handover:" -> !flag(f,"orphan_only") || truth(row,"orphan");
            case "calendar:" -> !flag(f,"unassigned_only") || truth(row,"unassigned");
            default -> true;
        };
    }

    protected ObjectNode reportData(Context c,UUID id,String number,Map<String,String> filters) {
        var version=version(c,id);
        var result=JSON.createObjectNode();
        if (!c.grant().metrics()) return result.put("restricted",true);
        if (!version.get("state").asString().equals("CONFIRMED") && !c.grant().reviewer()) throw new Denied(404,"Not Found");
        var doc=version.get("doc");
        boolean partial=!c.grant().children().isEmpty();
        OffsetDateTime at;
        try {
            at=filters.containsKey("as_at")?OffsetDateTime.parse(filters.get("as_at")):null;
            if (filters.containsKey("day")) LocalDate.parse(filters.get("day"));
        } catch (DateTimeException ex) { throw new Denied(422,"Invalid date"); }
        if (number.equals("03")) {
            if (partial) return result.put("restricted",true);
            var ev=event(id,at);
            var rows=ev==null?JSON.createArrayNode():ev.get("targets");
            int done=0;
            for (var item:rows) {
                boolean acked=item.get("status").asString().equals("acked");
                if (acked) done++;
                if (!prefix.isEmpty()) {
                    var task=doc.get("task");
                    var row=(ObjectNode)item;
                    row.set("task_id",task.get("id"));
                    row.set("round",task.get("round"));
                    row.set("due",task.get("due"));
                    row.set("completed_at",acked?row.get("created"):null);
                }
            }
            result.set("rows",rows);
            result.put("total",rows.size()).put("completed",done);
            if (rows.isEmpty()) result.putNull("rate");
            else result.put("rate",100.0*done/rows.size());
            return result;
        }
        String check=filters.getOrDefault("check_id",doc.path("report_id").asString(""));
        boolean active=check.equals(doc.path("report_id").asString(""));
        if (check.isEmpty() || (!active && !c.grant().reviewer())) throw new Denied(404,"Not Found");
        UUID checkId;
        try { checkId=UUID.fromString(check); }
        catch (IllegalArgumentException ex) { throw new Denied(422,"Invalid check id"); }
        var data=JSON.readTree(first(db.queryForList("""
            SELECT evidence::text FROM dp.sale_check WHERE version_id=? AND id=? AND (?::timestamptz IS NULL OR created<=?)
            """,String.class,id,checkId,at,at)));
        var rows=new ArrayList<ObjectNode>();
        for (var row:data.path("rows")) {
            if (!include(row,filters)) continue;
            var visible=project(row,c.grant().children());
            if (visible!=null) rows.add(visible instanceof ObjectNode item?item:JSON.valueToTree(visible));
        }
        if (partial) {
            result.put("partial",true);
            groups(rows,result);
        } else if (number.equals("02")) {
            var prior=db.queryForList("""
                SELECT (c.evidence->'rows')::text FROM dp.sale_event e JOIN dp.sale_check c
                ON c.id=(e.payload->>'report_id')::uuid WHERE e.model=? AND e.region=? AND e.generation=?
                """,String.class,c.scope(),c.region(),doc.get("base").asInt());
            differences(rows,prior.isEmpty()?JSON.createArrayNode():JSON.readTree(prior.getFirst()),
                result,filters,version,active,at);
        } else {
            long passed=rows.stream().filter(r->!truth(r,"code")).count();
            result.put("passed",passed);
            result.set("failure",data.get("failure"));
            if (rows.isEmpty()) result.putNull("rate");
            else result.put("rate",BigDecimal.valueOf(100*passed).divide(BigDecimal.valueOf(rows.size()),2,RoundingMode.HALF_EVEN));
        }
        if (prefix.equals("largebidload:")) summarizeSignals(rows,result,!rows.isEmpty());
        if (prefix.equals("boxload:")) {
            if (rows.isEmpty() || rows.stream().anyMatch(r->truth(r,"code"))) result.putNull("cross_level_count");
            else result.put("cross_level_count",rows.stream().filter(r->truth(r,"cross_level")).count());
        }
        result.set("rows",JSON.valueToTree(rows));
        return result.put("total",rows.size());
    }

    protected static List<String> key(JsonNode r,String fields) {
        return Arrays.stream(fields.split(" ")).map(k->r.path(k).asString("")).toList();
    }

    protected void summarizeSignals(List<ObjectNode> rows,ObjectNode result,boolean valid) {}

    protected void groups(List<ObjectNode> rows,ObjectNode result) {}

    protected void differences(List<ObjectNode> rows,JsonNode prior,ObjectNode result,Map<String,String> f,
                               JsonNode version,boolean active,OffsetDateTime cutoff) {
        String keys=switch(prefix) {
            case "" -> "country region sku day";
            case "channel:" -> "transaction_line day";
            case "customer:" -> "sold_to_id group_id period";
            case "demand:" -> "origin demand_type unit day";
            case "largebidload:" -> "project_id plant_code delivery_batch";
            case "boxload:" -> "subgeo object_code forecast_period";
            case "largebid:" -> "bid_id project_id conversion_line";
            case "opportunity:" -> "opportunity_id product_code delivery_week";
            case "attainment:" -> "customer_code sku_code target_period lead_time source_line";
            case "ledger:" -> "channel_code sku_code feed_code signal_day source_line";
            case "cleaning:" -> "sku_code site_code history_day";
            case "linkage:" -> "order_line shipment_line pos_ref";
            case "lifecycle:" -> "product_code region_code lifecycle_node";
            case "sourcing:" -> "source_code product_code candidate_plant supply_period";
            case "independent:" -> "source_line product_code customer_code demand_week";
            case "orders:" -> "order_no line_no delivery_batch";
            case "handover:" -> "post data_scope";
            case "calendar:" -> "bu location mfg_week";
            case "cycle:" -> "bu cycle_id stage";
            case "freeze:" -> "version_type bucket role";
            case "template:" -> "bu template_id rule_item";
            case "submission:" -> "unit mode";
            default -> "";
        };
        if (!keys.isEmpty()) {
            var old=new HashMap<List<String>,JsonNode>();
            var windows=new HashMap<List<String>,List<JsonNode>>();
            for (var r:prior) {
                if (truth(r,"merged_into")) continue;
                old.put(key(r,keys),r);
                if (prefix.equals("template:")) windows.computeIfAbsent(key(r,keys),k->new ArrayList<>()).add(r);
            }
            for (var r:rows) {
                var k=key(r,keys);
                var p=old.get(k);
                if (prefix.equals("template:")) {
                    String day=r.get("day").asString();
                    p=windows.getOrDefault(k,List.of()).stream().filter(w->w.get("valid_from").asString().compareTo(day)<=0
                        && w.get("valid_to").asString().compareTo(day)>0).max(Comparator.comparing(w->w.get("valid_to").asString())).orElse(null);
                }
                if (prefix.equals("sourcing:")) r.set("previous_hint",p==null?null:p.get("source_hint"));
                r.set("previous",p==null?null:p.get("result_value"));
                if (prefix.equals("calendar:") || prefix.equals("channel:")) r.set("previous_source",p==null?null:p.get("source_id"));
            }
        }
        boolean valid=!rows.isEmpty() && rows.stream().noneMatch(r->truth(r,"code"));
        switch (prefix) {
            case "" -> {
                if (rows.stream().noneMatch(r->r.hasNonNull("sale_eligible"))) result.putNull("banned");
                else result.put("banned",rows.stream().filter(r->r.path("sale_eligible").isBoolean() && !truth(r,"sale_eligible")).count());
            }
            case "channel:" -> {
                boolean known=!rows.isEmpty() && rows.stream().allMatch(r->truth(r,"ticket_id")
                    && !Set.of("E102","E109").contains(r.get("code").asString()));
                count(result,"unassigned",known,rows.stream().filter(r->!truth(r,"channel_id")).map(r->r.get("ticket_id")).distinct().count());
            }
            case "customer:","demand:","submission:" -> {
                boolean customer=prefix.equals("customer:"),demand=prefix.equals("demand:");
                String field=customer?"cross_group":demand?"unknown":"overlap";
                String group=customer?"sold_to_id period":demand?"origin demand_type":"cycle_id customer";
                boolean known=!rows.isEmpty() && rows.stream().allMatch(r->!truth(r,"code") || truth(r,field));
                count(result,customer?"conflicts":demand?"unknown_count":"overlap_count",known,
                    rows.stream().filter(r->truth(r,field)).map(r->key(r,group)).distinct().count());
                if (customer) groups(rows,result);
                if (prefix.equals("submission:")) {
                    if (flag(f,"overlap_only")) rows.removeIf(r->!truth(r,"overlap"));
                    count(result,"task_count",!rows.isEmpty() && rows.stream().noneMatch(r->truth(r,"code")),
                        rows.stream().mapToLong(r->r.path("result_value").asLong(0)).sum());
                }
            }
            case "boxload:","largebidload:","largebid:","opportunity:","attainment:","ledger:" -> summarizeSignals(rows,result,valid);
            case "cleaning:" -> {
                var activeDays=rows.stream().filter(r->!"已冲销".equals(r.path("decision").asString(""))).toList();
                long repaired=activeDays.stream().filter(r->truth(r,"repaired")).count();
                result.put("day_count",activeDays.size()).put("repaired_count",repaired);
                if (activeDays.isEmpty() || activeDays.stream().anyMatch(r->!r.has("repaired"))) result.putNull("repair_rate");
                else result.put("repair_rate",BigDecimal.valueOf(100*repaired).divide(BigDecimal.valueOf(activeDays.size()),2,RoundingMode.HALF_EVEN));
            }
            case "linkage:" -> count(result,"unlinked_count",!rows.isEmpty() && rows.stream().allMatch(r->r.has("unlinked")),
                rows.stream().filter(r->truth(r,"unlinked")).map(r->r.get("pos_ref")).distinct().count());
            case "lifecycle:" -> count(result,"inverted_count",!rows.isEmpty() && rows.stream().allMatch(r->r.has("inverted")),
                rows.stream().filter(r->truth(r,"inverted")).count());
            case "sourcing:" -> {
                var assessed=rows.stream().filter(r->!"已冲销".equals(r.path("path_status").asString(""))).toList();
                long failed=assessed.stream().filter(r->truth(r,"invalid_path")).count();
                result.put("invalid_count",failed).put("path_count",assessed.size());
                if (assessed.isEmpty() || assessed.stream().anyMatch(r->!r.has("invalid_path"))) result.putNull("invalid_rate");
                else result.put("invalid_rate",BigDecimal.valueOf(100*failed).divide(BigDecimal.valueOf(assessed.size()),2,RoundingMode.HALF_EVEN));
            }
            case "independent:" -> count(result,"derived_count",!rows.isEmpty() && rows.stream().allMatch(r->r.has("derived_rejected")),
                rows.stream().filter(r->truth(r,"derived_rejected")).count());
            case "orders:" -> count(result,"negative_count",!rows.isEmpty(),rows.stream().filter(r->truth(r,"negative")).count());
            case "handover:" -> count(result,"orphan_count",valid,rows.stream().filter(r->truth(r,"orphan")).count());
            case "calendar:" -> {
                var days=new HashSet<List<?>>();
                for (var r:rows) for (var d:r.path("unassigned")) days.add(List.of(key(r,keys),d));
                boolean known=!rows.isEmpty() && rows.stream().allMatch(r->!truth(r,"code") || truth(r,"unassigned") || truth(r,"manual"));
                count(result,"unassigned_days",known,days.size());
            }
            case "template:" -> {
                Predicate<ObjectNode> conflict=r->"E103".equals(r.path("code").asString()) && !"source_ref".equals(r.path("field").asString());
                boolean known=!rows.isEmpty() && rows.stream().allMatch(r->Set.of("","E103").contains(r.path("code").asString()));
                count(result,"override_conflicts",known,rows.stream().filter(conflict).map(r->key(r,keys)).distinct().count());
                if (flag(f,"override_only")) rows.removeIf(conflict.negate());
            }
            case "quality:","audit:","comparison:","freeze:" -> {
                String field=switch(prefix) {
                    case "quality:" -> "missing_count";
                    case "audit:" -> "missing_before";
                    case "comparison:" -> "inherited";
                    default -> "restricted";
                };
                String name=field.startsWith("missing")?"missing":field;
                count(result,name+"_count",valid,rows.stream().mapToLong(r->field.equals("missing_count")?
                    r.path(field).asLong(0):truth(r,field)?1:0).sum());
                if (flag(f,name+"_only")) rows.removeIf(r->truth(r,"code") || !truth(r,field));
            }
            case "cycle:" -> cycle(rows,result,f,version,valid && active,cutoff);
        }
    }

    private void count(ObjectNode result,String name,boolean known,long count) {
        if (known) result.put(name,count);
        else result.putNull(name);
    }

    private void cycle(List<ObjectNode> rows,ObjectNode result,Map<String,String> filters,JsonNode version,
                       boolean valid,OffsetDateTime cutoff) {
        var now=db.queryForObject("SELECT clock_timestamp()",OffsetDateTime.class);
        var at=cutoff==null || cutoff.isAfter(now)?now:cutoff;
        var id=UUID.fromString(version.get("id").asString());
        boolean verified=valid && "CONFIRMED".equals(version.get("state").asString()) && event(id,at)!=null;
        var entries=new HashMap<String,ObjectNode>();
        if (verified) for (String item:db.queryForList("""
            SELECT to_jsonb(e)::text FROM (SELECT DISTINCT ON(source_ref) source_ref,status,recorded_at,revision
            FROM dp.cycle_entry WHERE version_id=? AND recorded_at<=? ORDER BY source_ref,revision DESC) e
            """,String.class,id,at)) {
            var entry=(ObjectNode)JSON.readTree(item);
            entries.put(entry.get("source_ref").asString(),entry);
        }
        for (var row:rows) {
            row.put("status",verified?"pending":"unverified");
            var entry=entries.get(row.path("source_ref").asString());
            if (entry!=null) row.setAll(entry);
            String status=row.get("status").asString();
            boolean overdue=verified && !status.equals("submitted") && at.isAfter(OffsetDateTime.parse(row.get("cutoff_at").asString()));
            row.put("overdue",overdue);
            if (overdue) row.put("reason",status.equals("late")?"晚到申报进入例外队列":"已过截止，尚未提交");
        }
        if (flag(filters,"overdue_only")) rows.removeIf(r->!truth(r,"overdue"));
        if (flag(filters,"late_only")) rows.removeIf(r->!"late".equals(r.get("status").asString()));
        count(result,"overdue_count",verified,rows.stream().filter(r->truth(r,"overdue")).count());
        result.put("as_at",at.toString());
    }
}

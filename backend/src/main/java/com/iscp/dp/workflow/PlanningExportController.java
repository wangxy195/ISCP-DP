package com.iscp.dp.workflow;

import java.time.*;
import java.util.*;
import org.springframework.http.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.ObjectNode;

@Transactional
public abstract class PlanningExportController extends PlanningReportController {
    private static final String[] TEXT=("channel_id group_id period bu object_id revision master_version validity "+
        "request_no parent_version range_id leaf_key level_id responsibility template_id rule_item version_type "+
        "bucket role cycle_id stage mfg_week location fiscal_month post measure_kind origin demand_type unit sku code order_no line_no delivery_batch").split(" ");
    private static final String[] FLAGS=("unassigned_only conflicts_only overdue_only late_only restricted_only "+
        "override_only overlap_only missing_only inherited_only orphan_only unknown_only negative_only").split(" ");

    protected PlanningExportController(JdbcTemplate db,String feature,String prefix,String filters,String consumer,String fields) {
        super(db,feature,prefix,filters,consumer,fields);
    }

    protected abstract String differenceColumns();

    private List<String> fields(String number) {
        String columns=switch(number) {
            case "01" -> "row source_ref field code reason raw";
            case "02" -> differenceColumns();
            default -> prefix.isEmpty()?"event_id target seq status created":
                "event_id task_id round target due completed_at status seq created"+
                    (input.traced()?" release_id payload_digest retry_seq receipt":"");
        };
        return List.of(columns.split(" "));
    }

    private ObjectNode normalize(ObjectNode body) {
        var result=JSON.createObjectNode();
        result.putNull("version_id").putNull("report").putNull("day").putNull("check_id").putNull("as_at");
        for (String key:TEXT) result.put(key,"");
        for (String key:FLAGS) result.put(key,false);
        if (prefix.equals("largebidload:")) {
            for (String key:List.of("project_id","plant_code","delivery_batch")) result.put(key,"");
            result.put("suspended_only",false);
        }
        if (prefix.equals("boxload:")) {
            for (String key:List.of("subgeo","object_code","forecast_period")) result.put(key,"");
            result.put("cross_level_only",false);
        }
        if (prefix.equals("largebid:")) {
            for (String key:List.of("bid_id","project_id","conversion_line")) result.put(key,"");
            result.put("overlap_only",false);
        }
        if (prefix.equals("opportunity:")) {
            for (String key:List.of("opportunity_id","product_code","delivery_week")) result.put(key,"");
            result.put("unphased_only",false);
        }
        if (prefix.equals("attainment:")) {
            for (String key:List.of("customer_code","sku_code","target_period","lead_time","period_from","period_to")) result.put(key,"");
            result.put("sample_only",false);
        }
        if (prefix.equals("ledger:")) {
            for (String key:List.of("channel_code","sku_code","feed_code","signal_day","signal_from","signal_to")) result.put(key,"");
            result.put("missing_only",false);
        }
        if (prefix.equals("cleaning:")) {
            for (String key:List.of("sku_code","site_code","history_day")) result.put(key,"");
            result.put("repaired_only",false);
        }
        if (prefix.equals("linkage:")) {
            for (String key:List.of("order_line","shipment_line","pos_ref")) result.put(key,"");
            result.put("unlinked_only",false);
        }
        if (prefix.equals("lifecycle:")) {
            for (String key:List.of("product_code","region_code","lifecycle_node")) result.put(key,"");
            result.put("inverted_only",false);
        }
        if (prefix.equals("sourcing:")) {
            for (String key:List.of("source_code","product_code","candidate_plant","supply_period")) result.put(key,"");
            result.put("invalid_path_only",false);
        }
        if (prefix.equals("independent:")) {
            for (String key:List.of("source_line","product_code","customer_code","demand_week")) result.put(key,"");
            result.put("derived_only",false);
        }
        for (var entry:body.properties()) {
            String key=entry.getKey();
            var value=entry.getValue();
            if (!result.has(key) || (result.get(key).isBoolean()?!value.isBoolean():
                !value.isString() && !(value.isNull() && result.get(key).isNull())))
                throw new Denied(422,"Invalid export filter");
            if (value.isString()) result.put(key,value.asString().strip());
            else result.set(key,value);
        }
        if (!Set.of("01","02","03").contains(result.path("report").asString("")))
            throw new Denied(422,"Invalid report");
        try {
            result.put("version_id",UUID.fromString(result.get("version_id").asString("")).toString());
            if (result.hasNonNull("check_id")) result.put("check_id",UUID.fromString(result.get("check_id").asString()).toString());
            if (result.hasNonNull("day")) LocalDate.parse(result.get("day").asString());
            if (result.hasNonNull("as_at")) OffsetDateTime.parse(result.get("as_at").asString());
        } catch (DateTimeException | IllegalArgumentException ex) { throw new Denied(422,"Invalid filter value"); }
        return result;
    }

    @PostMapping("/exports")
    public ResponseEntity<?> export(@RequestParam("scope_id") String scope,@RequestParam String region,
            @RequestHeader("X-Demo-Actor") String actor,@RequestHeader("Idempotency-Key") String key,
            @RequestBody ObjectNode body) {
        var response=read(scope,region,actor,"POST.export","",c -> {
            if (key.isEmpty() || key.length()>128) throw new Denied(422,"Invalid key");
            ensure(c.grant().metrics() && c.grant().download(),"E101");
            var filters=normalize(body);
            var versionId=UUID.fromString(filters.get("version_id").asString());
            String number=filters.get("report").asString();
            db.queryForList("SELECT pg_advisory_xact_lock(hashtext(?),hashtext(?))",c.scope(),c.region());
            if (!number.equals("03") && !filters.hasNonNull("check_id"))
                filters.set("check_id",version(c,versionId).path("doc").get("report_id"));
            var old=db.queryForList("""
                SELECT x.id,r.filters=?::jsonb AS matches,jsonb_array_length(r.rows) AS count
                FROM dp.report_snapshot r JOIN dp.report_export x ON x.report_id=r.id
                WHERE model=? AND region=? AND actor=? AND idem=? AND r.kind=?
                """,filters.toString(),c.scope(),c.region(),actor,key,feature);
            if (!old.isEmpty()) {
                var item=old.getFirst();
                ensure(Boolean.TRUE.equals(item.remove("matches")),"E108");
                return item;
            }
            var params=new HashMap<String,String>();
            for (var field:filters.properties()) if (!field.getValue().isNull())
                params.put(field.getKey(),field.getValue().asString());
            var data=reportData(c,versionId,number,params);
            ensure(data.has("rows"),"E101");
            var rows=data.get("rows");
            UUID report=UUID.randomUUID(),id=UUID.randomUUID();
            var columns=fields(number);
            db.update("""
                INSERT INTO dp.report_snapshot(id,actor,model,region,kind,needs_quantity,needs_file,filters,rows,idem)
                VALUES(?,?,?,?,?,false,true,?::jsonb,?::jsonb,?)
                """,report,actor,c.scope(),c.region(),feature,filters.toString(),rows.toString(),key);
            var saved=JSON.readTree(db.queryForObject("SELECT rows::text FROM dp.report_snapshot WHERE id=?",String.class,report));
            db.update("INSERT INTO dp.report_export(id,report_id,fields,checksum) VALUES(?,?,?::jsonb,?)",
                id,report,JSON.writeValueAsString(columns),SnapshotDigest.hash(ReportCsv.render(saved,columns)));
            return Map.of("id",id,"count",rows.size());
        });
        return response.getStatusCode().is2xxSuccessful()?ResponseEntity.accepted().body(response.getBody()):response;
    }

    @GetMapping("/exports/{id}")
    public ResponseEntity<?> exportStatus(@PathVariable UUID id,@RequestHeader("X-Demo-Actor") String actor) {
        return fetch(id,actor,false);
    }

    @GetMapping("/exports/{id}/download")
    public ResponseEntity<?> download(@PathVariable UUID id,@RequestHeader("X-Demo-Actor") String actor) {
        return fetch(id,actor,true);
    }

    private ResponseEntity<?> fetch(UUID id,String actor,boolean download) {
        var jobs=db.queryForList("""
            SELECT to_jsonb(t)::text FROM (
                SELECT r.*,x.fields,x.expires_at AS expires,x.expires_at>now() AS valid
                FROM dp.report_snapshot r JOIN dp.report_export x ON r.id=x.report_id
                WHERE x.id=? AND r.actor=? AND r.kind=?
            ) t
            """,String.class,id,actor,feature);
        if (jobs.isEmpty()) return ResponseEntity.status(404).body(Map.of("detail","Not Found"));
        var job=JSON.readTree(jobs.getFirst());
        String scope=job.get("model").asString(),region=job.get("region").asString();
        boolean allowed;
        try {
            var g=grant(scope,region,actor);
            var f=job.get("filters");
            var v=version(new Context(scope,region,actor,g),UUID.fromString(f.get("version_id").asString()));
            allowed=job.get("valid").asBoolean() && g.metrics() && g.download() && (g.reviewer() ||
                (v.path("state").asString().equals("CONFIRMED") && (f.get("report").asString().equals("03")
                    || f.path("check_id").equals(v.path("doc").path("report_id")))));
        } catch (Denied ex) { allowed=false; }
        db.update("INSERT INTO dp.audit(request_id,actor,model,action,result) VALUES(?,?,?,?,?)",
            UUID.randomUUID(),actor,scope,feature+".export."+id,allowed?"200":"403");
        if (!allowed) return ResponseEntity.status(403).body(Map.of("detail",Map.of("code","E101","error_id",feature+".E101")));
        var rows=job.get("rows");
        if (!download) return ResponseEntity.ok(Map.of("status","ready","expires",job.get("expires"),"count",rows.size()));
        var columns=job.get("fields").valueStream().map(JsonNode::asString).toList();
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).contentType(MediaType.parseMediaType("text/csv"))
            .header("Content-Disposition","attachment; filename=\"sale-"+id+".csv\"").body(ReportCsv.render(rows,columns));
    }
}

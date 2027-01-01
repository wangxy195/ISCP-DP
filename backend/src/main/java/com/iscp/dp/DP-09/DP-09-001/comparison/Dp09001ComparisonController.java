package com.iscp.dp.dp09.dp09001.comparison;

import com.iscp.dp.workflow.CheckController;
import com.iscp.dp.workflow.PlanningSource;
import java.util.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/dp/v1/features/dp09001")
public class Dp09001ComparisonController extends CheckController {
    public Dp09001ComparisonController(JdbcTemplate db) {
        super(db, "DP-09-001", "comparison:", "parent_version=V01 range_id=EAST leaf_key=K01",
            "DP-07-001", "parent_version range_id leaf_key base_qty derived_qty relation",
            "BASE-01", "版本差", Dp09001ComparisonRules::new);
    }

    @Override
    protected tools.jackson.databind.JsonNode content(tools.jackson.databind.JsonNode rows) {
        return selectFields(rows,"source_ref day parent_version range_id leaf_key base_qty derived_qty change_type result_value inherited fact_ref cutoff parameters master_snapshot source_id snapshot source_hash");
    }

    @Override
    protected void parent(PlanningSource s,ObjectNode doc) {
        var parent=doc.putObject("parent").put("source_id",s.id()).put("source_hash",s.hash())
            .put("master_snapshot",s.snapshot()).put("snapshot",s.upstream().id());
        for (String field:List.of("parent_version","cutoff","parameters")) parent.set(field,s.config().get(field));
        var facts=parent.putObject("facts");
        for (var row:s.config().path("facts")) facts.set(row.get("leaf").asString(),row);
    }

    private String leaf(JsonNode row) {
        String value=row.get("leaf_key").asString();
        return value.equals("DEMO3")?"K01":value;
    }

    @Override
    protected ArrayNode lines(PlanningSource s,ObjectNode body,ObjectNode doc,String region) {
        boolean edit=body.path("edit_leaf").asBoolean(),replace=body.path("replace_snapshot").asBoolean();
        ensure(!edit || (doc!=null && !replace),"E106");
        if (doc!=null) ensure(body.hasNonNull("lines"),"E106");
        if (replace) ensure(body.hasNonNull("lines"),"E102");
        var supplied=(ArrayNode)(body.hasNonNull("lines")?body.get("lines"):JSON.createArrayNode());
        if (edit) {
            ensure(supplied.size()==1,"E106");
            var merged=JSON.createArrayNode();
            for (var row:doc.path("lines")) if (!leaf(row).equals(leaf(supplied.get(0)))) merged.add(row);
            merged.add(supplied.get(0));
            ensure(merged.size()<=10000,"E109");
            return merged;
        }
        if (replace || !body.hasNonNull("lines")) {
            var keys=new HashSet<String>();
            for (var row:supplied) keys.add(leaf(row));
            var facts=new TreeMap<String,JsonNode>();
            for (var f:s.config().path("facts")) facts.put(f.get("leaf").asString(),f);
            for (var entry:facts.entrySet()) {
                String k=entry.getKey(),qty=entry.getValue().get("quantity").asString();
                if (keys.contains(k)) continue;
                supplied.addObject().put("source_ref","COPY-"+k).put("business_date",s.config().get("day").asString())
                    .put("parent_version",s.config().get("parent_version").asString()).put("range_id",s.config().get("scope").asString())
                    .put("leaf_key",k).put("base_qty",qty).put("derived_qty",replace?"":qty).put("relation",replace?"删除":"同一叶键");
            }
        }
        return supplied;
    }

    private record Leaf(String range,String key) {}
    private Map<Leaf,String> quantities(JsonNode event) {
        Map<Leaf,String> values=new HashMap<>();
        if (event==null) return values;
        var payload=event.get("payload");
        var report=evidence(UUID.fromString(event.get("version_id").asString()),payload.get("report_id").asString());
        ensure(com.iscp.dp.workflow.SnapshotDigest.digest(report).equals(payload.get("result_hash").asString()),"E105");
        for (var row:report.get("rows")) if (row.hasNonNull("derived_qty"))
            values.put(new Leaf(row.get("range_id").asString(),row.get("leaf_key").asString()),row.get("derived_qty").asString());
        return values;
    }

    @Override
    protected void compensate(ObjectNode result,JsonNode previous,JsonNode event) {
        var before=quantities(previous);
        var after=quantities(event);
        var keys=new TreeSet<>(Comparator.comparing(Leaf::range).thenComparing(Leaf::key));
        keys.addAll(before.keySet());
        keys.addAll(after.keySet());
        result.set("reverses",previous==null?null:previous.path("payload").get("release_id"));
        var changes=result.putArray("adjustments");
        for (var key:keys) if (!Objects.equals(before.get(key),after.get(key))) {
            var row=changes.addObject().put("range_id",key.range).put("leaf_key",key.key).put("apply",after.get(key));
            if (!before.containsKey(key)) row.putNull("reverse");
            else row.put("reverse",new java.math.BigDecimal(before.get(key)).negate().stripTrailingZeros().toPlainString());
        }
    }

    @Override
    protected String differenceColumns() {
        return "source_ref day parent_version range_id leaf_key base_qty derived_qty change_type result_value inherited fact_ref cutoff parameters master_snapshot source_id snapshot source_hash reason code conflict raw";
    }

    @Override
    protected String publicationPath() { return "comparison"; }
}

package com.iscp.dp.dp15.dp15001.boxload;

import com.iscp.dp.workflow.CheckController;
import com.iscp.dp.workflow.PlanningSource;
import com.iscp.dp.access.EvidenceController.Context;
import tools.jackson.databind.json.JsonMapper;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.ObjectNode;
import java.util.*;
import tools.jackson.databind.node.ArrayNode;
import java.util.UUID;

@RestController
@RequestMapping("/api/dp/v1/features/dp15001")
public class Dp15001BoxloadController extends CheckController {
    private static final JsonMapper JSON=JsonMapper.builder().build();
    private static final String OUTPUT="source_ref day subgeo object_code forecast_period cto_qty mtm_qty product_level "
        +"box_total cross_level included_ref load_id load_mode unit model_code family mtm decision reason result_value source_id snapshot upstream cutoff";
    public Dp15001BoxloadController(JdbcTemplate db) {
        super(db,"DP-15-001","boxload:","subgeo=CN-E object_code=MA forecast_period=2027-04","DP-15-003",
            "subgeo object_code forecast_period cto_qty mtm_qty product_level","BOXLOAD-DEMO-01","整机暂存计量",Dp15001BoxloadRules::new);
    }
    @Override protected ArrayNode prepareReplacement(Context c,com.iscp.dp.workflow.PlanningSource source,
            ObjectNode body,ObjectNode doc,ArrayNode incoming) {
        var result=JSON.createArrayNode();
        ArrayNode old=JSON.createArrayNode();
        if (doc!=null) old=(ArrayNode)doc.path("lines");
        else {
            var prior=db.queryForList("""
                SELECT (v.doc->'lines')::text FROM dp.sale_event e JOIN dp.sale_version v ON v.id=e.version_id
                WHERE e.model=? AND e.region=? ORDER BY e.generation DESC LIMIT 1
                """,String.class,c.scope(),c.region());
            if (!prior.isEmpty()) old=(ArrayNode)JSON.readTree(prior.getFirst());
        }
        String subgeo=source.config().path("subgeo").asString();
        String period=source.config().path("forecast_period").asString();
        boolean incremental="INCREMENTAL".equals(source.config().path("load_mode").asString());
        var changed=new HashMap<String,JsonNode>();
        for (var row:incoming) changed.put(key(row),row);
        for (var row:old) {
            boolean inside=subgeo.equals(row.path("subgeo").asString()) && period.equals(row.path("forecast_period").asString());
            if (!inside) result.add(row);
            else if (incremental && !changed.containsKey(key(row))) result.add(row);
        }
        for (var row:incoming) result.add(row);
        ensure(result.size()<=10000,"E109");
        return result;
    }
    private static String key(JsonNode row) {
        return row.path("subgeo").asString()+"\u001f"+row.path("object_code").asString()+"\u001f"+row.path("forecast_period").asString();
    }

    @Override protected void summarizeSignals(List<ObjectNode> rows,ObjectNode result,boolean valid) {
        if (rows.isEmpty() || rows.stream().anyMatch(r->r.path("code").asString("").length()>0)) result.putNull("cross_level_count");
        else result.put("cross_level_count",rows.stream().filter(r->r.path("cross_level").asBoolean()).count());
    }
    @Override protected String differenceColumns() { return OUTPUT+" previous code raw"; }
    @Override protected String publicationPath() { return "box-forecast-staging"; }
    @Override protected JsonNode content(JsonNode rows) { return selectFields(rows,OUTPUT); }
}

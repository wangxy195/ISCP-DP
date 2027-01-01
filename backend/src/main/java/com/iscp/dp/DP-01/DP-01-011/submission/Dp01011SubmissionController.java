package com.iscp.dp.dp01.dp01011.submission;

import com.iscp.dp.workflow.CheckController;
import tools.jackson.databind.node.*;
import tools.jackson.databind.JsonNode;
import java.util.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import org.springframework.http.ResponseEntity;


@RestController
@RequestMapping("/api/dp/v1/features/dp01011")
public class Dp01011SubmissionController extends CheckController {
    public Dp01011SubmissionController(JdbcTemplate db) {
        super(db, "DP-01-011", "submission:", "cycle_id=2027-04 level_id=MODEL responsibility=E1",
            "DP-13-001", "cycle_id level_id responsibility plan_level submit_level child_count submitter auditor mode",
            "FLOW-01", "任务数", Dp01011SubmissionRules::new);
    }

    @Override
    protected String differenceColumns() {
        return "source_ref day cycle_id submit_level responsibility plan_level child_count customer machine configs submitter auditor mode unit batch segment source_id snapshot result_value previous reason code conflict merged_into escalate_to raw";
    }

    @Override
    protected String publicationPath() { return "submission-templates"; }

    @Override
    protected JsonNode content(JsonNode rows) {
        return selectFields(rows,"source_ref day cycle_id submit_level responsibility plan_level child_count customer machine configs submitter auditor mode unit batch segment source_id snapshot result_value");
    }

    @Override
    protected JsonNode publishedRows(JsonNode rows,boolean historical,java.time.LocalDate day) {
        Map<String,ObjectNode> tasks=new LinkedHashMap<>();
        Map<String,Set<JsonNode>> configs=new HashMap<>();
        for (var row:content(rows)) if ("1".equals(row.path("result_value").asString())) {
            String unit=row.get("unit").asString();
            tasks.put(unit,(ObjectNode)row);
            ((ObjectNode)row).putArray("source_refs");
            configs.put(unit,new LinkedHashSet<>());
        }
        for (var row:rows.valueStream().sorted(Comparator.comparingInt(v->v.path("row").asInt())).toList()) {
            String unit=row.path("unit").asString("");
            if (!tasks.containsKey(unit) || truth(row,"code") || row.path("mode").asString().equals("只读汇总")) continue;
            ((ArrayNode)tasks.get(unit).get("source_refs")).add(row.get("source_ref"));
            for (var config:row.path("configs")) configs.get(unit).add(config);
        }
        tasks.forEach((unit,item)->{
            item.set("configs",JSON.valueToTree(configs.get(unit)));
            item.put("child_count",Integer.toString(configs.get(unit).size()));
        });
        return JSON.valueToTree(tasks.values());
    }

    @GetMapping("/escalations")
    public ResponseEntity<?> escalations(@RequestParam("scope_id") String scope,@RequestParam String region,
            @RequestHeader("X-Demo-Actor") String actor) {
        return read(scope,region,actor,"GET.escalations","",c -> {
            require(c.grant().metrics() && c.grant().roles().contains("reviewer"));
            return db.query("""
                SELECT v.id,c.id,n.created,c.evidence->'escalations' AS items
                FROM dp.sale_version v JOIN dp.sale_check c ON c.version_id=v.id AND c.id::text=v.doc->>'report_id'
                JOIN dp.sale_notice n ON n.task=c.id::text
                WHERE v.model=? AND v.region=? AND v.state='DRAFT' AND n.kind=?
                """,(rs,i)->Map.of("version_id",rs.getString(1),"report_id",rs.getString(2),
                        "created",rs.getTimestamp(3).toInstant(),"items",JSON.readTree(rs.getString(4)).valueStream()
                        .filter(row->actor.equals(row.get("target").asString())).toList()),c.scope(),c.region(),"vacancy:"+actor);
        });
    }
}

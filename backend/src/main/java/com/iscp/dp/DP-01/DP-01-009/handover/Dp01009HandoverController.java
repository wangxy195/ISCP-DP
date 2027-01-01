package com.iscp.dp.dp01.dp01009.handover;

import com.iscp.dp.workflow.CheckController;
import tools.jackson.databind.node.*;
import tools.jackson.databind.JsonNode;
import java.util.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import org.springframework.http.ResponseEntity;


@RestController
@RequestMapping("/api/dp/v1/features/dp01009")
public class Dp01009HandoverController extends CheckController {
    public Dp01009HandoverController(JdbcTemplate db) {
        super(db, "DP-01-009", "handover:", "post=PLAN",
            "DP-13-001", "person post data_scope outgoing successor handover_at",
            "IAM-01", "当前主责", Dp01009HandoverRules::new);
    }

    @Override
    protected String differenceColumns() {
        return "source_ref day person post data_scope group outgoing successor handover_at result_value grants tasks signed_by snapshot previous reason code source_id orphan";
    }

    @Override
    protected String publicationPath() { return "policy"; }

    @Override
    protected JsonNode content(JsonNode rows) {
        return selectFields(rows,"source_ref day person post data_scope group outgoing successor handover_at result_value grants tasks signed_by snapshot");
    }

    @GetMapping("/inbox")
    @org.springframework.transaction.annotation.Transactional
    public ResponseEntity<?> inbox(@RequestParam("scope_id") String scope,@RequestParam String region,
            @RequestParam String post,@RequestHeader("X-Demo-Actor") String actor) {
        if (!validCode(scope) || !validCode(region) || !validCode(post) || !actor.matches("[a-z0-9]{1,32}")) return invalid();
        scope=scope.strip();
        post=post.strip();
        region=region.strip();
        if (region.contains(":") || db.queryForList("""
            SELECT 1 FROM dp.grant_scope WHERE tenant='T-DEMO' AND bu='MBG' AND model=? AND actor=? AND quantity
            """,scope,actor).isEmpty()) return ResponseEntity.status(404).body(Map.of("detail","Not Found"));
        region=prefix+region;
        db.queryForList("SELECT pg_advisory_xact_lock_shared(hashtext(?),hashtext(?))",scope,region);
        var releases=db.queryForList("""
            SELECT e.payload::text,e.generation FROM dp.sale_event e JOIN dp.sale_check c ON c.id=(e.payload->>'report_id')::uuid
            WHERE e.model=? AND e.region=? AND c.evidence->'rows' @> ?::jsonb ORDER BY e.generation DESC LIMIT 1
            """,scope,region,JSON.writeValueAsString(List.of(Map.of("post",post))));
        var sources=new com.iscp.dp.workflow.PlanningSource.Reader(db,scope);
        var tasks=JSON.createArrayNode();
        int generation=0;
        String dataScope="";
        try {
            if (!releases.isEmpty()) {
                var event=releases.getFirst();
                generation=((Number)event.get("generation")).intValue();
                var payload=JSON.readTree((String)event.get("payload"));
                var s=sources.get(region,payload.get("source_id").asString());
                var report=evidence(UUID.fromString(payload.get("version_id").asString()),payload.get("report_id").asString());
                if (!s.valid() || !s.hash().equals(report.get("source_hash").asString())
                        || !com.iscp.dp.workflow.SnapshotDigest.digest(report).equals(payload.get("result_hash").asString()))
                    return stale();
                for (var row:report.get("rows")) if (post.equals(row.get("post").asString())) {
                    dataScope=row.get("data_scope").asString();
                    for (var task:row.get("tasks")) if (actor.toUpperCase(Locale.ROOT).equals(task.get("owner").asString())) tasks.add(task);
                    break;
                }
            } else {
                var ids=db.queryForList("""
                    SELECT id FROM dp.sale_source WHERE model=? AND region=? AND available<=now() ORDER BY available LIMIT 1
                    """,String.class,scope,region);
                var source=sources.get(region,ids.getFirst());
                if (!source.valid()) return stale();
                var node=source.config().path("posts").path(post);
                if (actor.toUpperCase(Locale.ROOT).equals(node.path("owner").asString(""))) {
                    dataScope=node.get("customer").asString();
                    for (String suffix:List.of("SUB","REV")) tasks.addObject().put("id",post+"-"+suffix)
                        .put("kind",suffix.equals("SUB")?"提报":"审批").put("owner",node.get("owner").asString())
                        .put("due",node.get("due").asString()).put("status","待办");
                }
            }
        } catch (NoSuchElementException | Denied ex) { return ResponseEntity.status(404).body(Map.of("detail","Not Found")); }
        if (tasks.isEmpty()) return ResponseEntity.status(404).body(Map.of("detail","Not Found"));
        return ResponseEntity.ok().cacheControl(org.springframework.http.CacheControl.noStore())
            .body(Map.of("post",post,"data_scope",dataScope,"generation",generation,"tasks",tasks));
    }

    private ResponseEntity<?> stale() {
        return ResponseEntity.status(409).body(Map.of("detail",Map.of("code","E105","error_id",feature+".E105")));
    }
}

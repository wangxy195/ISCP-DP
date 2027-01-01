package com.iscp.dp.workflow;

import java.util.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.ObjectNode;

@Component
public class PlanningCheckWorker {
    private final JdbcTemplate db;
    private final JsonMapper json;
    private final Map<String,CheckController> features=new TreeMap<>();

    public PlanningCheckWorker(JdbcTemplate db,JsonMapper json,List<CheckController> controllers) {
        this.db=db;
        this.json=json;
        for (var controller:controllers) features.put(controller.namespace(),controller);
    }

    @Scheduled(fixedDelay=500)
    @Transactional
    public void check() {
        var candidates=db.queryForList("""
            SELECT to_jsonb(v)::text FROM dp.sale_version v WHERE state='CHECKING'
            ORDER BY created LIMIT 1 FOR UPDATE SKIP LOCKED
            """,String.class);
        if (candidates.isEmpty()) return;
        var version=(ObjectNode)json.readTree(candidates.getFirst());
        String region=version.get("region").asString();
        var controller=features.get(region.substring(0,region.indexOf(':')+1));
        if (controller==null) throw new IllegalStateException("Missing planning evaluator");
        controller.complete(version);
    }
}

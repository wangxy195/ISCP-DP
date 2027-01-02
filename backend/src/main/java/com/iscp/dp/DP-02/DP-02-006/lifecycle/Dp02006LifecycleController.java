package com.iscp.dp.dp02.dp02006.lifecycle;

import com.iscp.dp.workflow.CheckController;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import tools.jackson.databind.JsonNode;

@RestController
@RequestMapping("/api/dp/v1/features/dp02006")
public class Dp02006LifecycleController extends CheckController {
    private static final String OUTPUT="source_ref day product_code region_code lifecycle_node launch_date end_date evaluation_date "
        +"approval_status replacement_product change_seq event_type reversal_ref updated_at received_at "
        +"phase_code result_value source_id snapshot product_version cutoff";
    public Dp02006LifecycleController(JdbcTemplate db) {
        super(db,"DP-02-006","lifecycle:","product_code=K01 region_code=CN-E lifecycle_node=W01","DP-04-003",
            "product_code region_code lifecycle_node launch_date end_date evaluation_date approval_status replacement_product change_seq event_type reversal_ref updated_at received_at",
            "PLM-DEMO-01","阶段",Dp02006LifecycleRules::new);
    }
    @Override protected String differenceColumns() { return OUTPUT+" previous inverted code reason raw events"; }
    @Override protected String publicationPath() { return "lifecycle-snapshots"; }
    @Override protected JsonNode content(JsonNode rows) { return selectFields(rows,OUTPUT); }
}

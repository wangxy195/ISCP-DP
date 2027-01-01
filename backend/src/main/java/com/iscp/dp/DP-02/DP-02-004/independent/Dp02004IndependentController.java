package com.iscp.dp.dp02.dp02004.independent;

import com.iscp.dp.workflow.CheckController;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import tools.jackson.databind.JsonNode;

@RestController
@RequestMapping("/api/dp/v1/features/dp02004")
public class Dp02004IndependentController extends CheckController {
    private static final String OUTPUT="source_ref day source_line product_code customer_code demand_week change_seq "
        +"old_qty new_qty derived independent_qty result_value delta unit source_id snapshot cutoff event_type reversal_ref";
    public Dp02004IndependentController(JdbcTemplate db) {
        super(db,"DP-02-004","independent:","source_line product_code customer_code demand_week","DP-07-007",
            "source_line product_code customer_code demand_week old_qty new_qty derived parent_ref change_seq event_type reversal_ref updated_at received_at",
            "IND-DEMO-01","有效数量",Dp02004IndependentRules::new);
    }
    @Override protected String differenceColumns() { return OUTPUT+" previous parent_ref code reason raw events"; }
    @Override protected String publicationPath() { return "independent-candidates"; }
    @Override protected JsonNode content(JsonNode rows) { return selectFields(rows,OUTPUT); }
}

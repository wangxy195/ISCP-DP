package com.iscp.dp.dp02.dp02005.sourcing;

import com.iscp.dp.workflow.CheckController;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import tools.jackson.databind.JsonNode;

@RestController
@RequestMapping("/api/dp/v1/features/dp02005")
public class Dp02005SourcingController extends CheckController {
    private static final String OUTPUT="source_ref day source_code product_code candidate_plant supply_period plant "
        +"source_hint available_qty result_value path_status valid_from valid_to change_seq unit source_id snapshot product_version cutoff event_type reversal_ref";
    public Dp02005SourcingController(JdbcTemplate db) {
        super(db,"DP-02-005","sourcing:","source_code=EXT01 product_code=K01 candidate_plant=A01 supply_period=2027-W13","DP-16-001",
            "source_code product_code candidate_plant supply_period plant source_hint available_qty change_seq event_type reversal_ref updated_at received_at",
            "SRC-DEMO-01","新增需求",Dp02005SourcingRules::new);
    }
    @Override protected String differenceColumns() { return OUTPUT+" previous_hint code reason raw events"; }
    @Override protected String publicationPath() { return "sourcing-snapshots"; }
    @Override protected JsonNode content(JsonNode rows) { return selectFields(rows,OUTPUT); }
}

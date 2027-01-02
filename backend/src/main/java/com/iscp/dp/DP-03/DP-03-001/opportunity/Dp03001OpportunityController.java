package com.iscp.dp.dp03.dp03001.opportunity;

import com.iscp.dp.workflow.CheckController;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.ObjectNode;
import java.util.List;
import java.math.BigDecimal;

@RestController
@RequestMapping("/api/dp/v1/features/dp03001")
public class Dp03001OpportunityController extends CheckController {
    private static final String OUTPUT="source_ref day opportunity_id product_code delivery_week remaining_qty win_rate week_count "
        +"change_seq event_type reversal_ref updated_at received_at "
        +"project_ref stage_code total_qty converted_qty order_ref large_order_ref close_date offset_days delivery_date weighted_qty schedule unphased_qty decision reason result_value source_id snapshot upstream unit cutoff";
    public Dp03001OpportunityController(JdbcTemplate db) {
        super(db,"DP-03-001","opportunity:","opportunity_id=O01 product_code=K01 delivery_week=2027-W14","DP-07-007",
            "opportunity_id product_code delivery_week remaining_qty win_rate week_count change_seq event_type reversal_ref updated_at received_at",
            "OPPORTUNITY-DEMO-01","每周候选",Dp03001OpportunityRules::new);
    }
    @Override protected void summarizeSignals(List<ObjectNode> rows,ObjectNode result,boolean valid) {
        if (!valid) result.putNull("unphased_total");
        else result.put("unphased_total",rows.stream()
            .map(r->new BigDecimal(r.path("unphased_qty").asString()))
            .reduce(BigDecimal.ZERO,BigDecimal::add).stripTrailingZeros().toPlainString());
    }
    @Override protected String differenceColumns() { return OUTPUT+" previous code raw events"; }
    @Override protected String publicationPath() { return "weighted-opportunities"; }
    @Override protected JsonNode content(JsonNode rows) { return selectFields(rows,OUTPUT); }
}

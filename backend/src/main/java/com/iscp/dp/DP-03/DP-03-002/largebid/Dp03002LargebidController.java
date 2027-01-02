package com.iscp.dp.dp03.dp03002.largebid;

import com.iscp.dp.workflow.CheckController;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.ObjectNode;
import java.util.List;

@RestController
@RequestMapping("/api/dp/v1/features/dp03002")
public class Dp03002LargebidController extends CheckController {
    private static final String OUTPUT="source_ref day bid_id project_id conversion_line forecast_qty converted_qty cancel_qty "
        +"change_seq event_type reversal_ref updated_at received_at "
        +"opportunity_id delivery_batch win_rate balance_qty withheld_qty conversions overlap_orders decision reason result_value source_id snapshot upstream unit cutoff";
    public Dp03002LargebidController(JdbcTemplate db) {
        super(db,"DP-03-002","largebid:","bid_id=B01 project_id=P01 conversion_line=L01","DP-15-002",
            "bid_id project_id conversion_line forecast_qty converted_qty cancel_qty change_seq event_type reversal_ref updated_at received_at",
            "LARGEBID-DEMO-01","未转候选",Dp03002LargebidRules::new);
    }
    @Override protected void summarizeSignals(List<ObjectNode> rows,ObjectNode result,boolean valid) {
        if (rows.isEmpty() || rows.stream().anyMatch(r->!r.has("overlap_orders"))) result.putNull("overlap_count");
        else result.put("overlap_count",rows.stream().flatMap(r->r.path("overlap_orders").valueStream()).distinct().count());
    }
    @Override protected String differenceColumns() { return OUTPUT+" previous code raw events"; }
    @Override protected String publicationPath() { return "bid-conversions"; }
    @Override protected JsonNode content(JsonNode rows) { return selectFields(rows,OUTPUT); }
}

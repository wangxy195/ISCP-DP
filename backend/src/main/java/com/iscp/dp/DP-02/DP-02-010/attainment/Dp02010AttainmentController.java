package com.iscp.dp.dp02.dp02010.attainment;

import com.iscp.dp.workflow.CheckController;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.ObjectNode;
import java.util.*;

@RestController
@RequestMapping("/api/dp/v1/features/dp02010")
public class Dp02010AttainmentController extends CheckController {
    private static final String OUTPUT="source_ref day customer_code sku_code target_period lead_time due_qty shipped_qty next_qty source_line "
        +"change_seq event_type reversal_ref updated_at received_at "
        +"due_date closed_at attainment sample sample_count due_total shipped_total decision reason result_value source_id snapshot upstream unit cutoff";
    public Dp02010AttainmentController(JdbcTemplate db) {
        super(db,"DP-02-010","attainment:","customer_code=C01 sku_code=K01 target_period=2027-03 lead_time=L1","DP-07-005",
            "customer_code sku_code target_period lead_time due_qty shipped_qty next_qty source_line change_seq event_type reversal_ref updated_at received_at",
            "ATTAINMENT-DEMO-01","校准建议",Dp02010AttainmentRules::new);
    }
    @Override protected void summarizeSignals(List<ObjectNode> rows,ObjectNode result,boolean valid) {
        if (!valid) result.putNull("valid_samples");
        else result.put("valid_samples",rows.stream().filter(r->truth(r,"sample")).count());
    }
    @Override protected boolean matches(JsonNode row,Map<String,String> filters,JsonNode config,boolean draft) {
        String start=filters.getOrDefault("period_from",""),end=filters.getOrDefault("period_to","");
        if (!start.isEmpty() || !end.isEmpty()) {
            if ((!start.isEmpty() && !Dp02010AttainmentRules.validPeriod(start)) ||
                    (!end.isEmpty() && !Dp02010AttainmentRules.validPeriod(end)) ||
                    (!end.isEmpty() && start.compareTo(end)>0)) throw new Denied(422,"Invalid target period");
            String day=row.path("target_period").asString("");
            if (draft && day.equals("DEMO3")) day="2027-03";
            if (day.compareTo(start)<0 || (!end.isEmpty() && day.compareTo(end)>0)) return false;
        }
        return super.matches(row,filters,config,draft);
    }
    @Override protected String differenceColumns() { return OUTPUT+" previous code raw events"; }
    @Override protected String publicationPath() { return "customer-forecasts"; }
    @Override protected JsonNode content(JsonNode rows) { return selectFields(rows,OUTPUT); }
}

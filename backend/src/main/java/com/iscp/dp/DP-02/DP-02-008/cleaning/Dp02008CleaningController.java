package com.iscp.dp.dp02.dp02008.cleaning;

import com.iscp.dp.workflow.CheckController;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import tools.jackson.databind.JsonNode;

@RestController
@RequestMapping("/api/dp/v1/features/dp02008")
public class Dp02008CleaningController extends CheckController {
    private static final String OUTPUT="source_ref day sku_code site_code history_day raw_qty stockout_flag median_qty "
        +"change_seq event_type reversal_ref updated_at received_at "
        +"actual_ref evidence_ref clean_value repaired sample_refs decision channel phase_code result_value source_id snapshot upstream unit cutoff";
    public Dp02008CleaningController(JdbcTemplate db) {
        super(db,"DP-02-008","cleaning:","sku_code=K01 site_code=DC01 history_day=2027-04-01","DP-04-001",
            "sku_code site_code history_day raw_qty stockout_flag median_qty change_seq event_type reversal_ref updated_at received_at",
            "CLEAN-DEMO-01","训练值",Dp02008CleaningRules::new);
    }
    @Override protected String differenceColumns() { return OUTPUT+" previous excluded code reason raw events"; }
    @Override protected String publicationPath() { return "training-series"; }
    @Override protected JsonNode content(JsonNode rows) { return selectFields(rows,OUTPUT); }
}

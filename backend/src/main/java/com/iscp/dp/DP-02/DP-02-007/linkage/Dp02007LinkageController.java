package com.iscp.dp.dp02.dp02007.linkage;

import com.iscp.dp.workflow.CheckController;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import tools.jackson.databind.JsonNode;

@RestController
@RequestMapping("/api/dp/v1/features/dp02007")
public class Dp02007LinkageController extends CheckController {
    private static final String OUTPUT="source_ref day order_line shipment_line pos_ref ordered_qty shipped_qty pos_qty "
        +"change_seq event_type reversal_ref updated_at received_at "
        +"link_share linked_shipped linked_pos unexplained_shipped unexplained_pos link_status result_value source_id snapshot upstream unit cutoff";
    public Dp02007LinkageController(JdbcTemplate db) {
        super(db,"DP-02-007","linkage:","order_line=O01 shipment_line=H01 pos_ref=P01","DP-02-009",
            "order_line shipment_line pos_ref ordered_qty shipped_qty pos_qty change_seq event_type reversal_ref updated_at received_at",
            "LINK-DEMO-01","在途链差额",Dp02007LinkageRules::new);
    }
    @Override protected String differenceColumns() { return OUTPUT+" previous unlinked code reason raw events"; }
    @Override protected String publicationPath() { return "transaction-links"; }
    @Override protected JsonNode content(JsonNode rows) { return selectFields(rows,OUTPUT); }
}

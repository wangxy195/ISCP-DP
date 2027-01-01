package com.iscp.dp.dp02.dp02001.orders;

import com.iscp.dp.workflow.CheckController;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import tools.jackson.databind.JsonNode;

@RestController
@RequestMapping("/api/dp/v1/features/dp02001")
public class Dp02001OrdersController extends CheckController {
    private static final String OUTPUT="source_ref day order_no line_no delivery_batch change_seq ordered_qty shipped_qty cancelled_qty open_qty actual_qty unit source_id snapshot cutoff";
    public Dp02001OrdersController(JdbcTemplate db) {
        super(db,"DP-02-001","orders:","order_no=SO01 line_no=001 delivery_batch=B01","DP-06-001",
            "order_no line_no delivery_batch ordered_qty shipped_qty cancelled_qty change_seq event_type shipment_id reversal_ref updated_at received_at source_system",
            "ERP-DEMO-01","未交量",Dp02001OrdersRules::new);
    }
    @Override protected String differenceColumns() { return OUTPUT+" previous code reason raw events"; }
    @Override protected String publicationPath() { return "order-balances"; }
    @Override protected JsonNode content(JsonNode rows) { return selectFields(rows,OUTPUT); }
}

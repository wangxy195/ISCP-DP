package com.iscp.dp.dp02.dp02009.ledger;

import com.iscp.dp.workflow.CheckController;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.ObjectNode;
import java.util.*;

@RestController
@RequestMapping("/api/dp/v1/features/dp02009")
public class Dp02009LedgerController extends CheckController {
    private static final String OUTPUT="source_ref day channel_code sku_code feed_code signal_day shipped_qty sold_qty activated_qty ordered_qty inventory_qty inventory_at source_line "
        +"change_seq event_type reversal_ref updated_at received_at "
        +"signal_basis missing decision result_value source_id snapshot upstream unit cutoff";
    public Dp02009LedgerController(JdbcTemplate db) {
        super(db,"DP-02-009","ledger:","channel_code=DIRECT sku_code=K01 feed_code=ERP signal_day=2027-04-01","DP-07-001",
            "channel_code sku_code feed_code signal_day shipped_qty sold_qty activated_qty ordered_qty inventory_qty inventory_at source_line change_seq event_type reversal_ref updated_at received_at",
            "LEDGER-DEMO-01","发运口径",Dp02009LedgerRules::new);
    }
    @Override protected void summarizeSignals(List<ObjectNode> rows,ObjectNode result,boolean valid) {
        Dp02009LedgerRules.summarize(rows,result,valid);
    }
    @Override protected boolean matches(JsonNode row,Map<String,String> filters,JsonNode config,boolean draft) {
        String start=filters.getOrDefault("signal_from",""),end=filters.getOrDefault("signal_to","");
        if (!start.isEmpty() || !end.isEmpty()) {
            if ((!start.isEmpty() && !Dp02009LedgerRules.validDay(start)) ||
                    (!end.isEmpty() && !Dp02009LedgerRules.validDay(end)) ||
                    (!end.isEmpty() && start.compareTo(end)>0)) throw new Denied(422,"Invalid signal period");
            String day=row.path("signal_day").asString("");
            if (draft && day.equals("DEMO4")) day="2027-04-01";
            if (day.compareTo(start)<0 || (!end.isEmpty() && day.compareTo(end)>0)) return false;
        }
        return super.matches(row,filters,config,draft);
    }
    @Override protected String differenceColumns() { return OUTPUT+" previous code reason raw events"; }
    @Override protected String publicationPath() { return "signal-snapshots"; }
    @Override protected JsonNode content(JsonNode rows) { return selectFields(rows,OUTPUT); }
}

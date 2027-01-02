package com.iscp.dp.dp15.dp15002.largebidload;

import com.iscp.dp.workflow.CheckController;
import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.RestController;
import tools.jackson.databind.node.ObjectNode;

@RestController
@org.springframework.web.bind.annotation.RequestMapping("/api/dp/v1/features/dp15002")
public class Dp15002LargebidloadController extends CheckController {
    private static final String OUTPUT="source_ref day project_id plant_code delivery_batch largebid_total plant_name included_consensus "
        +"reserved_qty ordinary_base_qty increment_qty disposition bid_id conversion_line opportunity_id source_id "
        +"snapshot upstream_source unit cutoff load_id load_mode";

    public Dp15002LargebidloadController(JdbcTemplate db) {
        super(db,"DP-15-002","largebidload:","project_id=P200 plant_code=PLANT-A delivery_batch=D03","DP-16-003",
            "project_id plant_code delivery_batch largebid_total plant_name included_consensus",
            "LBLOAD-DEMO-01","指定厂保留",Dp15002LargebidloadRules::new);
    }

    @Override protected void summarizeSignals(List<ObjectNode> rows,ObjectNode result,boolean valid) {
        long suspended=rows.stream().filter(r->truth(r,"code")).map(r->r.path("project_id").asString("")).distinct().count();
        result.put("suspended_projects",suspended);
        if (rows.isEmpty() || suspended>0 || !valid) result.putNull("reserved_total");
        else result.put("reserved_total",rows.stream().map(r->new java.math.BigDecimal(r.path("reserved_qty").asString()))
            .reduce(java.math.BigDecimal.ZERO,java.math.BigDecimal::add).toPlainString());
    }

    @Override protected String differenceColumns() { return OUTPUT+" previous code raw"; }
    @Override protected String publicationPath() { return "largebid-factory-load"; }
    @Override protected tools.jackson.databind.JsonNode content(tools.jackson.databind.JsonNode rows) {
        return selectFields(rows,OUTPUT);
    }
}

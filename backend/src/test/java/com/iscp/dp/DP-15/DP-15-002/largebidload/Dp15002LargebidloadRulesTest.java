package com.iscp.dp.dp15.dp15002.largebidload;

import org.junit.jupiter.api.Test;
import tools.jackson.databind.node.ObjectNode;
import static com.iscp.dp.workflow.PlanningFixtures.*;
import static org.junit.jupiter.api.Assertions.*;

class Dp15002LargebidloadRulesTest {
    private ObjectNode line(String project,String plant,String day,String consensus) {
        return JSON.createObjectNode().put("source_ref","S01").put("business_date",day)
            .put("project_id",project).put("plant_code",plant).put("delivery_batch","D03")
            .put("largebid_total","200").put("plant_name","A厂").put("included_consensus",consensus);
    }
    private ObjectNode evaluateRows(ObjectNode... rows) {
        var cfg=JSON.createObjectNode().put("cutoff","2027-04-03T18:00:00+08:00").put("load_id","LBLOAD-01")
            .put("load_mode","FULL").put("upstream_source","LARGEBID-DEMO-03").put("unit","件");
        cfg.putArray("projects").add(JSON.createObjectNode().put("bid_id","B03").put("project_id","P200")
            .put("conversion_line","L03").put("opportunity_id","O200").put("delivery_batch","D03").put("forecast_qty",200));
        cfg.putArray("factories").add(JSON.createObjectNode().put("bid_id","B03").put("project_id","P200")
            .put("conversion_line","L03").put("delivery_batch","D03").put("plant_code","PLANT-A")
            .put("plant_name","A厂").put("valid_from","2027-01-01").put("valid_to","2027-12-31").put("eligible",true));
        var inputs=JSON.createArrayNode(); for(var row:rows) inputs.add(row);
        return evaluate("DP-15-002",new Dp15002LargebidloadRules(),cfg.toString(),"{}",inputs);
    }
    @Test void includedAmountIsReservedAndRemovedFromOrdinaryBase() {
        var result=evaluateRows(line("P200","PLANT-A","2027-04-01","是"));
        assertEquals("200",result.at("/rows/0/reserved_qty").asString());
        assertEquals("0",result.at("/rows/0/ordinary_base_qty").asString());
        assertEquals("已含于大单，从普通分厂基数扣除",result.at("/rows/0/disposition").asString());
    }
    @Test void independentIncrementDoesNotReduceOrdinaryBase() {
        var result=evaluateRows(line("P200","PLANT-A","2027-04-01","否"));
        assertEquals("200",result.at("/rows/0/increment_qty").asString());
        assertEquals("200",result.at("/rows/0/ordinary_base_qty").asString());
    }
    @Test void missingProjectFactoryOrExpiredFactoryIsBlocked() {
        assertEquals("E104",evaluateRows(line("P999","PLANT-A","2027-04-01","是")).at("/rows/0/code").asString());
        assertEquals("E104",evaluateRows(line("P200","PLANT-X","2027-04-01","是")).at("/rows/0/code").asString());
        var expired=line("P200","PLANT-A","2028-01-01","是");
        assertEquals("E104",evaluateRows(expired).at("/rows/0/code").asString());
    }
    @Test void invalidFactorySuspendsWholeProjectAndClearsReservation() {
        var report=evaluateRows(line("P200","PLANT-A","2027-04-01","是"),
            line("P200","PLANT-X","2027-04-01","是").put("source_ref","S02"));
        assertEquals(2,report.path("errors").asInt());
        for (var row:report.path("rows")) assertFalse(row.has("reserved_qty"));
    }
    @Test void invalidDayOrExcludedEndDateCannotReserve() {
        for (String day:new String[]{"2027-02-30","2027-12-31","2026-12-31"})
            assertEquals("E104",evaluateRows(line("P200","PLANT-A",day,"是")).at("/rows/0/code").asString());
    }
}

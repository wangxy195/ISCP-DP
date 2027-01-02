package com.iscp.dp.dp02.dp02010.attainment;

import org.junit.jupiter.api.Test;
import tools.jackson.databind.node.ObjectNode;
import static com.iscp.dp.workflow.PlanningFixtures.*;
import static org.junit.jupiter.api.Assertions.*;

class Dp02010AttainmentRulesTest {
    private ObjectNode line(String ref,String due,String shipped) {
        return JSON.createObjectNode().put("source_ref",ref).put("business_date","2027-04-01")
            .put("customer_code","C01").put("sku_code","K01").put("target_period","2027-03").put("lead_time","L1")
            .put("due_qty",due).put("shipped_qty",shipped).put("next_qty","100")
            .put("change_seq","1").put("event_type","REVISION");
    }
    private ObjectNode check(ObjectNode... lines) {
        var inputs=JSON.createArrayNode();
        for (var line:lines) inputs.add(line);
        return evaluate("DP-02-010",new Dp02010AttainmentRules(),"""
            {"cutoff":"2027-04-01T18:00:00+08:00","periods":{
                "2027-03":{"due_date":"2027-03-31","closed_at":"2027-04-01T00:00:00Z"},
                "2027-02":{"due_date":"2027-02-28","closed_at":"2027-04-01T11:00:00Z"},
                "2027-04":{"due_date":"2027-04-30"}}}
            ""","{}",inputs);
    }
    @Test void weightedAndIsolated() {
        var r=check(line("A","120","90"),line("B","80","10"),line("C","10","13").put("lead_time","L2"),
            line("D","10","9").put("customer_code","C02"),line("E","10","9").put("sku_code","K02"));
        assertEquals("50",r.at("/rows/0/result_value").asString());
        assertEquals("50.00%",r.at("/rows/1/attainment").asString());
        assertEquals("130",r.at("/rows/2/result_value").asString());
    }
    @Test void zeroAndOpenExcluded() {
        var r=check(line("A","120","90"),line("B","0","100"),line("C","10","100").put("target_period","2027-02"),
            line("D","10","").put("target_period","2027-04"));
        assertEquals("未关账",r.at("/rows/0/result_value").asString());
        assertEquals("75",r.at("/rows/1/result_value").asString());
        assertEquals("未定义",r.at("/rows/2/result_value").asString());
        assertEquals("未到期",r.at("/rows/3/result_value").asString());
    }
    @Test void noDoubleRounding() {
        assertEquals("33.33333333",check(line("A","3","1")).at("/rows/0/result_value").asString());
        assertEquals("0",check(line("A","3","0")).at("/rows/0/result_value").asString());
        assertEquals("E102",check(line("A","3","")).at("/rows/0/code").asString());
    }
    @Test void duplicateAndConflict() {
        assertEquals(1,check(line("X","120","90"),line("X","120","90")).path("duplicates").asInt());
        assertEquals(2,check(line("X","120","90"),line("X","120","99")).path("errors").asInt());
    }
}

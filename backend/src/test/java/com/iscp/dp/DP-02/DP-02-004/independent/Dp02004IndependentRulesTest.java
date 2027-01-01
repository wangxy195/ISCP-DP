package com.iscp.dp.dp02.dp02004.independent;

import org.junit.jupiter.api.Test;
import tools.jackson.databind.node.ObjectNode;
import static com.iscp.dp.workflow.PlanningFixtures.*;
import static org.junit.jupiter.api.Assertions.*;

class Dp02004IndependentRulesTest {
    private ObjectNode line(int seq,String qty) {
        return JSON.createObjectNode().put("source_ref","S"+seq).put("business_date","2027-04-01")
            .put("source_line","0001").put("product_code","P1").put("customer_code","C1").put("demand_week","2027-W13")
            .put("old_qty","80").put("new_qty",qty).put("derived","否").put("change_seq",Integer.toString(seq))
            .put("event_type","REVISION").put("updated_at","2027-04-01T09:00:00+08:00").put("received_at","2027-04-01T10:00:00Z");
    }

    private ObjectNode check(ObjectNode... lines) {
        var inputs=JSON.createArrayNode();
        for(var row:lines) inputs.add(row);
        return evaluate("DP-02-004",new Dp02004IndependentRules(),"""
            {"cutoff":"2027-04-01T18:00:00+08:00","unit":"件"}
            ""","{}",inputs);
    }

    @Test void newestPerCustomerWithoutAddingOldRevisions() {
        var report=check(line(3,"90.00000001"),line(2,"82"),line(3,"12").put("customer_code","C2"));
        assertEquals(2,report.get("passed").asInt());
        var r=report.path("rows").get(0);
        assertEquals("90.00000001",r.get("independent_qty").asString());
        assertEquals("10.00000001",r.get("delta").asString());
        assertEquals(2,r.get("events").size());
    }

    @Test void derivedRowsCannotHideParent() {
        for(var flag:new String[]{"是","否"}) {
            var r=check(line(1,"90").put("derived",flag).put("parent_ref","BOM01")).path("rows").get(0);
            assertEquals("R04",r.path("rule").asString());
            assertTrue(r.path("reason").asString().contains("BOM01"));
            assertFalse(r.has("independent_qty"));
        }
    }

    @Test void reversalNeedsSameKeyAndCurrentRevision() {
        var reversal=line(3,"0").put("event_type","REVERSAL").put("reversal_ref","S1");
        assertEquals("E104",check(reversal).path("rows").get(0).path("code").asString());
        assertEquals("0",check(reversal,line(1,"80")).path("rows").get(0).path("result_value").asString());
        assertTrue(check(line(1,"80"),line(2,"85"),reversal).path("errors").asInt()>0);
        assertTrue(check(line(1,"80").put("customer_code","C2"),reversal).path("errors").asInt()>0);
    }

    @Test void duplicateConflictAndCutoff() {
        assertEquals(1,check(line(1,"90"),line(1,"90")).path("duplicates").asInt());
        assertEquals(2,check(line(1,"90"),line(1,"91").put("source_ref","other")).path("errors").asInt());
        assertEquals("E105",check(line(1,"90").put("received_at","2027-04-01T10:00:00.000001Z"))
            .path("rows").get(0).path("code").asString());
    }
}

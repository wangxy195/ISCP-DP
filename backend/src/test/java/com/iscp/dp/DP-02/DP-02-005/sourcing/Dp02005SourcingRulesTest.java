package com.iscp.dp.dp02.dp02005.sourcing;

import org.junit.jupiter.api.Test;
import tools.jackson.databind.node.ObjectNode;
import static com.iscp.dp.workflow.PlanningFixtures.*;
import static org.junit.jupiter.api.Assertions.*;

class Dp02005SourcingRulesTest {
    private ObjectNode line(int seq,String hint) {
        return JSON.createObjectNode().put("source_ref","S"+seq).put("business_date","2027-04-01")
            .put("source_code","0001").put("product_code","K01").put("candidate_plant","A01").put("supply_period","2027-W13")
            .put("plant","A01").put("source_hint",hint).put("available_qty","90").put("change_seq",Integer.toString(seq))
            .put("event_type","REVISION").put("updated_at","2027-04-01T09:00:00+08:00").put("received_at","2027-04-01T10:00:00Z");
    }

    private ObjectNode check(ObjectNode... lines) {
        var inputs=JSON.createArrayNode();
        for(var row:lines) inputs.add(row);
        return evaluate("DP-02-005",new Dp02005SourcingRules(),"""
            {"cutoff":"2027-04-02T18:00:00+08:00","unit":"件","paths":[{"source_code":"0001","product_code":"K01",
            "plant":"A01","start":"2027-04-01","end":"2027-04-02"}]}
            ""","{}",inputs);
    }

    @Test void latestSignalNeverAddsDemand() {
        var r=check(line(3,"70%"),line(2,"0.2"),line(3,"0.7")).path("rows").get(0);
        assertEquals("0",r.path("result_value").asString());
        assertEquals("0.7",r.path("source_hint").asString());
        assertEquals("待核对",r.path("path_status").asString());
        assertEquals("0001",r.path("source_code").asString());
        assertFalse(r.has("allocation"));
    }

    @Test void pathIsScopedAndEndExclusive() {
        for(var r:new ObjectNode[]{line(1,"0").put("business_date","2027-04-02"),line(1,"100%").put("source_code","1"),
            line(1,"0").put("product_code","k01")}) {
            var row=check(r).path("rows").get(0);
            assertEquals("R04",row.path("rule").asString());
            assertTrue(row.path("invalid_path").asBoolean());
            assertEquals("未核实",row.path("result_value").asString());
        }
    }

    @Test void invalidRatesAndConflictingRevisions() {
        for (String h:new String[]{"101%","70","-1","1.01","NaN"})
            assertEquals("E109",check(line(1,h)).path("rows").get(0).path("code").asString());
        assertEquals(2,check(line(1,"0"),line(1,"1")).path("errors").asInt());
        assertEquals(1,check(line(1,"1").put("available_qty","-1")).path("errors").asInt());
    }

    @Test void reversalWaitsForOriginalAndKeepsZeroDistinct() {
        var cancel=line(2,"0").put("event_type","REVERSAL").put("reversal_ref","S1").put("available_qty","0");
        assertEquals(1,check(cancel).path("errors").asInt());
        assertEquals("已冲销",check(cancel,line(1,"1")).path("rows").get(0).path("path_status").asString());
        assertEquals("E105",check(line(2,"1").put("received_at","2027-04-02T10:00:01Z")).path("rows").get(0).path("code").asString());
    }
}

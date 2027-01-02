package com.iscp.dp.dp02.dp02007.linkage;

import org.junit.jupiter.api.Test;
import tools.jackson.databind.node.ObjectNode;
import static com.iscp.dp.workflow.PlanningFixtures.*;
import static org.junit.jupiter.api.Assertions.*;

class Dp02007LinkageRulesTest {
    private ObjectNode line(String order) {
        return JSON.createObjectNode().put("source_ref",order).put("business_date","2027-04-01")
            .put("order_line",order).put("shipment_line","H").put("pos_ref","P")
            .put("ordered_qty","100").put("shipped_qty","60").put("pos_qty","35")
            .put("change_seq","1").put("event_type","REVISION");
    }

    private ObjectNode check(ObjectNode... lines) {
        var inputs=JSON.createArrayNode();
        for (var row:lines) inputs.add(row);
        return evaluate("DP-02-007",new Dp02007LinkageRules(),"""
            {"cutoff":"2027-04-01T18:00:00+08:00","bridges":[
             {"order_line":"A","shipment_line":"H","pos_ref":"P","business_date":"2027-04-01","link_share":0.6},
             {"order_line":"B","shipment_line":"H","pos_ref":"P","business_date":"2027-04-01","link_share":0.4},
             {"order_line":"C","shipment_line":"H","pos_ref":"P","business_date":"2027-04-01","link_share":0.5},
             {"order_line":"D","shipment_line":"J","pos_ref":"P","business_date":"2027-04-01","link_share":0.7},
             {"order_line":"E","shipment_line":"H","pos_ref":"Q","business_date":"2027-04-01","link_share":0.7}]}
            ""","{}",inputs);
    }

    @Test void partialFlowAndResidual() {
        var row=check(line("A")).at("/rows/0");
        assertEquals("15",row.path("result_value").asString());
        assertEquals("24",row.path("unexplained_shipped").asString());
        assertEquals("14",row.path("unexplained_pos").asString());
        assertTrue(row.path("unlinked").asBoolean());
    }

    @Test void completeSplitAndReplay() {
        var r=check(line("B"),line("A"),line("A"));
        assertEquals(2,r.path("passed").asInt());
        assertEquals("15",r.at("/rows/0/result_value").asString());
        assertEquals("10",r.at("/rows/1/result_value").asString());
        assertFalse(r.at("/rows/0/unlinked").asBoolean());
    }

    @Test void blockBothTicketDimensions() {
        for (var other:new ObjectNode[]{line("C"),line("D").put("shipment_line","J"),line("E").put("pos_ref","Q"),
                line("B").put("pos_qty","36")}) {
            var r=check(line("A"),other);
            assertEquals(2,r.path("errors").asInt());
            assertEquals("R04",r.at("/rows/0/rule").asString());
            assertEquals("未核实",r.at("/rows/1/result_value").asString());
        }
    }

    @Test void preserveNegativeFlowAndRejectUnknownOrMalformedInputs() {
        assertEquals("-3",check(line("A").put("pos_qty","65")).at("/rows/0/result_value").asString());
        assertEquals("E104",check(line("a")).at("/rows/0/code").asString());
        assertEquals("E109",check(line("A").put("pos_qty","-1")).at("/rows/0/code").asString());
    }
}

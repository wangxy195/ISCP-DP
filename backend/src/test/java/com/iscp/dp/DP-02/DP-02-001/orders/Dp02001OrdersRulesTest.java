package com.iscp.dp.dp02.dp02001.orders;

import org.junit.jupiter.api.Test;
import tools.jackson.databind.node.ObjectNode;
import static com.iscp.dp.workflow.PlanningFixtures.*;
import static org.junit.jupiter.api.Assertions.*;

class Dp02001OrdersRulesTest {
    private ObjectNode snapshot(String ref,int seq,String shipped) {
        return JSON.createObjectNode().put("source_ref",ref).put("business_date","2027-04-01")
            .put("order_no","0001").put("line_no","010").put("delivery_batch","B1")
            .put("ordered_qty","100").put("cancelled_qty","10").put("shipped_qty",shipped)
            .put("source_system","ERP-DEMO").put("change_seq",Integer.toString(seq)).put("event_type","SNAPSHOT")
            .put("updated_at","2027-04-01T09:00:00+08:00").put("received_at","2027-04-01T10:00:00+08:00");
    }

    private ObjectNode shipment(String ref,int seq,String qty) {
        return snapshot(ref,seq,qty).put("event_type","SHIPMENT").put("ordered_qty","")
            .put("cancelled_qty","").put("shipment_id",ref);
    }

    private ObjectNode check(ObjectNode... lines) {
        var inputs=JSON.createArrayNode();
        for(var row:lines) inputs.add(row);
        return evaluate("DP-02-001",new Dp02001OrdersRules(),"""
            {"cutoff":"2027-04-01T18:00:00+08:00","source_system":"ERP-DEMO","unit":"件"}
            ""","{}",inputs);
    }

    @Test void newestSnapshotAndOnlyLaterUniqueShipments() {
        var next=shipment("A",4,"0.00000001");
        var report=check(snapshot("S3",3,"30"),snapshot("S2",2,"20"),shipment("B",2,"10"),next,next.deepCopy(),
            next.deepCopy().put("source_ref","REPEAT"));
        var row=report.get("rows").get(0);
        assertEquals(1,report.get("passed").asInt());
        assertEquals(1,report.get("duplicates").asInt());
        assertEquals("59.99999999",row.get("open_qty").asString());
        assertEquals("30.00000001",row.get("actual_qty").asString());
        assertEquals("S3",row.get("source_ref").asString());
    }

    @Test void reversalWaitsForOriginalAndCannotBeAppliedTwice() {
        var base=snapshot("S1",1,"30");
        var ship=shipment("A",2,"5");
        var reversal=shipment("B",3,"5").put("event_type","REVERSAL").put("reversal_ref","A");
        assertTrue(check(base,reversal).get("errors").asInt()>0);
        assertEquals("60",check(base,reversal,ship).get("rows").get(0).get("open_qty").asString());
        var duplicate=reversal.deepCopy().put("source_ref","C").put("shipment_id","C");
        assertTrue(check(base,ship,reversal,duplicate).get("errors").asInt()>0);
    }

    @Test void preserveNegativeBalanceAndSeparateBatches() {
        var report=check(snapshot("S1",1,"91"),snapshot("S2",1,"90").put("delivery_batch","B2"));
        assertEquals(1,report.get("negative_count").asInt());
        assertEquals(50,report.get("rate").asInt());
        assertEquals("-1",report.get("rows").get(0).get("open_qty").asString());
        assertEquals("0",report.get("rows").get(1).get("open_qty").asString());
    }

    @Test void conflictingSequenceOrReferenceIsNotOverwritten() {
        for(var row:new ObjectNode[]{snapshot("S1",2,"40"),snapshot("S2",1,"40")}) {
            var report=check(snapshot("S1",1,"30"),row);
            assertEquals("E103",report.get("rows").get(0).get("code").asString());
            assertEquals(2,report.get("errors").asInt());
        }
    }

    @Test void cutoffUsesInstants() {
        var row=snapshot("S",1,"30").put("received_at","2027-04-01T10:00:00Z");
        assertEquals(1,check(row).get("passed").asInt());
        row.put("received_at","2027-04-01T10:00:00.000001Z");
        assertEquals("E105",check(row).get("rows").get(0).get("code").asString());
    }
}

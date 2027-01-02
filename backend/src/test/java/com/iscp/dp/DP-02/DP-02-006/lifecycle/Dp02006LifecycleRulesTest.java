package com.iscp.dp.dp02.dp02006.lifecycle;

import org.junit.jupiter.api.Test;
import tools.jackson.databind.node.ObjectNode;
import static com.iscp.dp.workflow.PlanningFixtures.*;
import static org.junit.jupiter.api.Assertions.*;

class Dp02006LifecycleRulesTest {
    private ObjectNode line(int seq,String day) {
        return JSON.createObjectNode().put("source_ref","S"+seq).put("business_date","2027-04-01")
            .put("product_code","K01").put("region_code","CN-E").put("lifecycle_node","W01")
            .put("launch_date","2027-04-01").put("end_date","2027-06-30").put("evaluation_date",day)
            .put("change_seq",Integer.toString(seq)).put("approval_status","APPROVED")
            .put("event_type","REVISION").put("updated_at","2027-04-01T09:00:00+08:00").put("received_at","2027-04-01T10:00:00Z");
    }

    private ObjectNode check(ObjectNode... lines) {
        var inputs=JSON.createArrayNode();
        for (var row:lines) inputs.add(row);
        return evaluate("DP-02-006",new Dp02006LifecycleRules(),"""
            {"cutoff":"2027-04-01T18:00:00+08:00","paths":[{"sku":"K01","start":"2027-04-01","end":"2027-04-02"}]}
            ""","{}",inputs);
    }

    @Test void inclusiveBoundaries() {
        for (var date:new String[]{"2027-04-01","2027-06-30"})
            assertEquals("在售",check(line(1,date)).at("/rows/0/result_value").asString());
        assertEquals("未上市",check(line(1,"2027-03-31")).at("/rows/0/result_value").asString());
        assertEquals("退市",check(line(1,"2027-07-01")).at("/rows/0/result_value").asString());
    }

    @Test void approvedOnly() {
        var pending=line(4,"2027-03-01").put("approval_status","PENDING");
        var row=check(pending,line(3,"2027-04-01"),line(2,"2027-07-01")).at("/rows/0");
        assertEquals("ON_SALE",row.path("phase_code").asString());
        assertEquals(3,row.path("events").size());
        assertEquals(1,check(pending).path("errors").asInt());
    }

    @Test void rejectUnknownDimensionsAndDates() {
        var base=line(1,"2027-04-01");
        for (var field:new String[]{"replacement_product","product_code","region_code","end_date","approval_status"})
            assertEquals(1,check(base.deepCopy().put(field,"UNKNOWN")).path("errors").asInt());
        assertTrue(check(base.put("end_date","2027-03-31")).at("/rows/0/inverted").asBoolean());
    }

    @Test void overlapsIncludeSharedEnd() {
        var a=line(1,"2027-04-01");
        var b=line(1,"2027-07-01").put("lifecycle_node","W02").put("launch_date","2027-06-30").put("end_date","2027-08-01");
        assertEquals(2,check(a,b).path("errors").asInt());
        assertEquals(0,check(a,b.put("launch_date","2027-07-01")).path("errors").asInt());
    }
}

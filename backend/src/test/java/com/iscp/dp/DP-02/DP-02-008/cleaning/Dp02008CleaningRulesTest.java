package com.iscp.dp.dp02.dp02008.cleaning;

import org.junit.jupiter.api.Test;
import tools.jackson.databind.node.ObjectNode;
import static com.iscp.dp.workflow.PlanningFixtures.*;
import static org.junit.jupiter.api.Assertions.*;

class Dp02008CleaningRulesTest {
    private ObjectNode day(String date,int qty) {
        return JSON.createObjectNode().put("sku_code","K01").put("site_code","DC01").put("history_day",date)
            .put("channel","DIRECT").put("phase_code","SALE").put("actual_ref",date).put("raw_qty",qty);
    }

    private ObjectNode line() {
        return day("2027-04-01",0).put("source_ref","S01").put("business_date","2027-04-01")
            .put("stockout_flag","是").put("change_seq","1").put("event_type","REVISION");
    }

    private ObjectNode check(ObjectNode input,ObjectNode... days) {
        var cfg=JSON.createObjectNode().put("cutoff","2027-04-01T18:00:00+08:00");
        var observations=cfg.putArray("observations");
        for (var d:days) observations.add(d);
        return (ObjectNode)evaluate("DP-02-008",new Dp02008CleaningRules(),cfg.toString(),"{}",
            JSON.createArrayNode().add(input)).at("/rows/0");
    }

    private ObjectNode target() { return day("2027-04-01",0).put("evidence_ref","OOS"); }

    @Test void comparableMedianOnly() {
        var r=check(line(),target(),day("2027-03-25",24),day("2027-03-18",16),
            day("2027-03-11",88).put("abnormal",true),day("2027-03-04",88).put("channel","OTHER"),
            day("2027-02-25",88).put("phase_code","RAMP"),day("2027-02-18",88).put("evidence_ref","OOS2"),
            day("2027-03-24",88),day("2027-04-08",88),day("2027-02-11",88).put("site_code","OTHER"));
        assertEquals("20",r.path("clean_value").asString());
        assertEquals("0",r.path("raw_qty").asString());
        assertEquals(2,r.path("sample_refs").size());
        assertEquals(6,r.path("excluded").size());
        assertTrue(r.path("repaired").asBoolean());
    }

    @Test void flagAloneCannotRepairZero() {
        var r=check(line().put("median_qty","80"),day("2027-04-01",0));
        assertEquals("0",r.path("result_value").asString());
        assertFalse(r.has("clean_value"));
        assertEquals("R04",r.path("rule").asString());
    }

    @Test void rejectMissingOrConflictingEvidence() {
        assertEquals("E104",check(line(),target()).path("code").asString());
        assertEquals("E103",check(line().put("raw_qty","1"),target()).path("code").asString());
        assertEquals("E103",check(line().put("stockout_flag","否"),target()).path("code").asString());
        assertEquals("E103",check(line().put("median_qty","80"),target(),day("2027-03-25",20)).path("code").asString());
    }

    @Test void preserveDecimalMedianAndBlockFutureHistory() {
        var r=check(line(),target(),day("2027-03-25",0),day("2027-03-18",1));
        assertEquals("0.5",r.path("result_value").asString());
        assertEquals("E109",check(line().put("history_day","2027-04-02")).path("code").asString());
    }
}

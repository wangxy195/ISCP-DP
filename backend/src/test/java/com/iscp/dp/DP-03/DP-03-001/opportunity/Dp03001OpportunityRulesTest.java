package com.iscp.dp.dp03.dp03001.opportunity;

import org.junit.jupiter.api.Test;
import tools.jackson.databind.node.ObjectNode;
import static com.iscp.dp.workflow.PlanningFixtures.*;
import static org.junit.jupiter.api.Assertions.*;

class Dp03001OpportunityRulesTest {
    private ObjectNode line() {
        return JSON.createObjectNode().put("source_ref","S01").put("business_date","2027-04-01")
            .put("opportunity_id","O01").put("product_code","K01").put("delivery_week","2027-W14")
            .put("remaining_qty","200").put("win_rate","0.6").put("week_count","3")
            .put("change_seq","1").put("event_type","REVISION");
    }
    private ObjectNode project() {
        var p=JSON.createObjectNode().put("opportunity_id","O01").put("product_code","K01")
            .put("total_qty",200).put("converted_qty",0).put("win_rate",0.6).put("week_count",3)
            .put("close_date","2027-04-01").put("offset_days",7);
        p.putArray("approved_shares");
        return p;
    }
    private ObjectNode check(ObjectNode p,ObjectNode... lines) {
        var inputs=JSON.createArrayNode();
        for (var line:lines) inputs.add(line);
        var cfg=JSON.createObjectNode().put("cutoff","2027-04-01T18:00:00+08:00");
        cfg.putArray("projects").add(p);
        return evaluate("DP-03-001",new Dp03001OpportunityRules(),cfg.toString(),"{}",inputs);
    }
    @Test void offsetAndSingleDiscount() {
        var r=check(project(),line(),line());
        assertEquals(1,r.path("duplicates").asInt());
        assertEquals("120",r.at("/rows/0/weighted_qty").asString());
        assertEquals("40",r.at("/rows/0/result_value").asString());
        assertEquals("2027-W16",r.at("/rows/0/schedule/2/week").asString());
        assertEquals("E103",check(project(),line().put("delivery_week","2027-W13")).at("/rows/0/code").asString());
    }
    @Test void convertedAndDesignated() {
        var p=project().put("total_qty",100).put("converted_qty",40).put("win_rate",0.5);
        var l=line().put("remaining_qty","60").put("win_rate","0.5");
        assertEquals("30",check(p,l).at("/rows/0/weighted_qty").asString());
        assertEquals("0",check(p.put("large_order_ref","BIG"),l).at("/rows/0/weighted_qty").asString());
        assertEquals("E103",check(p,l.put("remaining_qty","100")).at("/rows/0/code").asString());
    }
    @Test void ambiguousSourceCannotContributeTwice() {
        var r=check(project(),line(),line().put("opportunity_id","O02"));
        assertEquals(2,r.path("errors").asInt());
        assertEquals("source_ref",r.at("/rows/1/field").asString());
        assertTrue(check(project(),line().put("remaining_qty","199")).at("/rows/0/weighted_qty").isMissingNode());
    }
    @Test void invalidRatesAndShares() {
        assertEquals("E109",check(project(),line().put("win_rate","60")).at("/rows/0/code").asString());
        var p=project();
        p.putArray("approved_shares").add(0.5).add(0.25).add(0.1);
        assertEquals("18",check(p,line()).at("/rows/0/unphased_qty").asString());
        p.putArray("approved_shares").add(0.5).add(0.4).add(0.3);
        assertEquals("E103",check(p,line()).at("/rows/0/code").asString());
    }
    @Test void fractionalSplitAndYearBoundary() {
        var p=project().put("total_qty",1).put("win_rate",1).put("close_date","2027-12-27");
        var r=check(p,line().put("remaining_qty","1").put("win_rate","1").put("delivery_week","2028-W01"));
        assertEquals("0.33333334",r.at("/rows/0/schedule/1/qty").asString());
        assertEquals("0",r.at("/rows/0/unphased_qty").asString());
    }
}

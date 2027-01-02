package com.iscp.dp.dp03.dp03002.largebid;

import org.junit.jupiter.api.Test;
import tools.jackson.databind.node.ObjectNode;
import static com.iscp.dp.workflow.PlanningFixtures.*;
import static org.junit.jupiter.api.Assertions.*;

class Dp03002LargebidRulesTest {
    private ObjectNode line() {
        return JSON.createObjectNode().put("source_ref","S01").put("business_date","2027-04-01")
            .put("bid_id","B01").put("project_id","P01").put("conversion_line","L01")
            .put("forecast_qty","100").put("converted_qty","40").put("cancel_qty","0")
            .put("change_seq","1").put("event_type","REVISION");
    }
    private ObjectNode event(int qty) {
        return line().put("order_ref","SO").put("order_qty",40).put("share_qty",qty).put("state","ACTIVE");
    }

    private ObjectNode check(double rate,ObjectNode input,ObjectNode... events) {
        var cfg=JSON.createObjectNode().put("cutoff","2027-04-01T18:00:00+08:00");
        cfg.putArray("projects").add(line().put("forecast_qty",100).put("cancel_qty",0).put("win_rate",rate));
        var chain=cfg.putArray("conversions");
        for (var e:events) chain.add(e);
        return evaluate("DP-03-002",new Dp03002LargebidRules(),cfg.toString(),"{}",JSON.createArrayNode().add(input));
    }

    @Test void confirmedOrderIsNeitherWeightedNorDebitedTwice() {
        var r=check(0.5,line(),event(30).put("consumption_ref","PUB"),event(10));
        assertEquals("30",r.at("/rows/0/result_value").asString());
        assertEquals("40",r.at("/rows/0/converted_qty").asString());
        assertEquals(2,r.at("/rows/0/conversions").size());
    }
    @Test void invalidRateIsNotAPercentage() {
        assertEquals("E109",check(50,line(),event(40)).at("/rows/0/code").asString());
    }
    @Test void otherBidOutsidePreviewStillCounts() {
        var r=check(1,line(),event(40),event(1).put("bid_id","B02"));
        assertEquals("R04",r.at("/rows/0/rule").asString());
        assertEquals("SO",r.at("/rows/0/overlap_orders/0").asString());
        assertEquals("未核实",r.at("/rows/0/result_value").asString());
    }
    @Test void cancellationRequiresOwnerEvidence() {
        var e=event(40).put("state","RESTORE");
        var input=line().put("converted_qty","0").put("owner_ref","fake");
        assertEquals("E104",check(1,input,e).at("/rows/0/code").asString());
        assertEquals("100",check(1,input,e.put("owner_ref","OK")).at("/rows/0/result_value").asString());
        assertEquals("60",check(1,input,e.put("state","WITHHOLD")).at("/rows/0/result_value").asString());
    }
    @Test void incompleteChainCannotBeConfirmed() {
        assertEquals("E103",check(1,line(),event(39)).at("/rows/0/code").asString());
        assertEquals("E104",check(1,line().put("conversion_line","other")).at("/rows/0/code").asString());
    }
}

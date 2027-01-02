package com.iscp.dp.dp15.dp15001.boxload;

import org.junit.jupiter.api.Test;
import tools.jackson.databind.node.ObjectNode;
import static com.iscp.dp.workflow.PlanningFixtures.*;
import static org.junit.jupiter.api.Assertions.*;

class Dp15001BoxloadRulesTest {
    private ObjectNode line(String level,String object,String cto,String mtm) {
        return JSON.createObjectNode().put("source_ref","S01").put("business_date","2027-04-01")
            .put("subgeo","CN-E").put("object_code",object).put("forecast_period","2027-04")
            .put("cto_qty",cto).put("mtm_qty",mtm).put("product_level",level);
    }
    private ObjectNode path() {return JSON.createObjectNode().put("model_code","MA").put("mtm","TA").put("family","F-A");}
    private ObjectNode check(String declared,ObjectNode... inputs) {
        var cfg=JSON.createObjectNode().put("cutoff","2027-04-01T18:00:00+08:00")
            .put("load_id","LOAD-01").put("subgeo","CN-E").put("forecast_period","2027-04")
            .put("product_level",declared).put("load_mode","FULL").put("included_mtm_qty",60).put("included_ref","MAP-01");
        cfg.putArray("paths").add(path()).add(path());
        var rows=JSON.createArrayNode(); for(var row:inputs) rows.add(row);
        return evaluate("DP-15-001",new Dp15001BoxloadRules(),cfg.toString(),"{}",rows);
    }
    @Test void declaredCtoKeepsIncludedMtmAsEvidence() {
        var r=check("CTO",line("CTO","MA","100","60"));
        assertEquals("100",r.at("/rows/0/result_value").asString());
        assertEquals("60",r.at("/rows/0/mtm_qty").asString());
        assertEquals("MA",r.at("/rows/0/model_code").asString());
        assertTrue(r.at("/rows/0/cross_level").asBoolean());
    }
    @Test void mtmLayerLoadsOnlyLeafQuantity() {
        var r=check("MTM",line("MTM","TA","100","60"));
        assertEquals("60",r.at("/rows/0/result_value").asString());
        assertEquals("F-A",r.at("/rows/0/family").asString());
    }
    @Test void undeclaredLayerAndMismatchedIncludedAmountSuspend() {
        assertEquals("E104",check("UNDECLARED",line("UNDECLARED","MA","100","60")).at("/rows/0/code").asString());
        assertEquals("E103",check("CTO",line("CTO","MA","100","61")).at("/rows/0/code").asString());
    }
    @Test void parentAndChildCannotBothContributeInOneFamilyPeriod() {
        var r=check("CTO",line("CTO","MA","100","60"),line("CTO","TA","100","60").put("source_ref","S02"));
        assertEquals(1,r.path("errors").asInt());
        assertEquals("E104",r.at("/rows/1/code").asString());
    }
}

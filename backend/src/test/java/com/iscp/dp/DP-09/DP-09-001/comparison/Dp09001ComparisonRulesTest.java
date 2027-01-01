package com.iscp.dp.dp09.dp09001.comparison;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import static com.iscp.dp.workflow.PlanningFixtures.*;

class Dp09001ComparisonRulesTest {
    @Test void zeroAndAbsenceAreDifferent() {
        var lines=JSON.createArrayNode();
        var delete=lines.addObject().put("source_ref","S1").put("business_date","2027-04-01")
            .put("parent_version","V01").put("range_id","EAST").put("leaf_key","K01")
            .put("base_qty","0").put("derived_qty","").put("relation","删除");
        lines.add(delete.deepCopy().put("source_ref","S2").put("leaf_key","K03")
            .put("base_qty","").put("derived_qty","0").put("relation","新增"));
        var report=evaluate("DP-09-001",new Dp09001ComparisonRules(),"""
            {"parent_version":"V01","scope":"EAST","day":"2027-04-01","leaves":["K01","K02","K03"],
             "cutoff":"2027-04-01T08:00:00Z","parameters":{"unit":"台"},
             "facts":[{"leaf":"K01","quantity":"0","ref":"A"},{"leaf":"K02","quantity":"100","ref":"B"}]}
            ""","{}",lines);
        assertEquals(2,lines.size());
        assertEquals(3,report.get("passed").asInt());
        var rows=report.get("rows");
        assertTrue(rows.get(0).get("derived_qty").isNull());
        assertEquals("0",rows.get(1).get("result_value").asString());
        assertTrue(rows.get(1).get("inherited").asBoolean());
        assertTrue(rows.get(2).get("base_qty").isNull());
        assertEquals("0",rows.get(2).get("derived_qty").asString());
    }
}

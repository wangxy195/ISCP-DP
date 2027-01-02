package com.iscp.dp.dp02.dp02009.ledger;

import java.util.*;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.node.ObjectNode;
import static com.iscp.dp.workflow.PlanningFixtures.*;
import static org.junit.jupiter.api.Assertions.*;

class Dp02009LedgerRulesTest {
    private ObjectNode line(String ref) {
        return JSON.createObjectNode().put("source_ref",ref).put("business_date","2027-04-01")
            .put("channel_code","DIRECT").put("sku_code","K01").put("feed_code","ERP").put("signal_day","2027-04-01")
            .put("shipped_qty","80").put("sold_qty","65").put("activated_qty","50")
            .put("change_seq","1").put("event_type","REVISION");
    }
    private ObjectNode check(ObjectNode... lines) {
        var inputs=JSON.createArrayNode();
        for (var line:lines) inputs.add(line);
        return evaluate("DP-02-009",new Dp02009LedgerRules(),"{\"cutoff\":\"2027-04-01T18:00:00+08:00\"}","{}",inputs);
    }
    @Test void distinctLinesOnly() {
        var report=check(line("A"),line("A"),line("B"));
        assertEquals(1,report.path("duplicates").asInt());
        assertEquals("80",report.at("/rows/0/result_value").asString());
        var out=JSON.createObjectNode();
        Dp02009LedgerRules.summarize(List.of((ObjectNode)report.at("/rows/0"),(ObjectNode)report.at("/rows/1")),out,true);
        assertEquals("160",out.at("/flows/shipped_qty").asString());
        assertEquals(1,out.path("expected_count").asInt());
    }
    @Test void conflictAndMissing() {
        assertEquals(2,check(line("A"),line("A").put("activated_qty","51")).path("errors").asInt());
        assertFalse(check(line("A").put("sold_qty","0")).at("/rows/0/missing").asBoolean());
        assertTrue(check(line("A").put("sold_qty","")).at("/rows/0/missing").asBoolean());
    }
    @Test void stockCutoffAndCollision() {
        var a=line("A").put("inventory_at","2027-04-01T09:00:00Z").put("inventory_qty","5");
        var b=line("B").put("inventory_at","2027-04-01T17:00:00+08:00").put("inventory_qty","7");
        assertEquals(2,check(a,b).path("errors").asInt());
        assertEquals("E105",check(a.put("inventory_at","2027-04-01T11:00:00Z")).at("/rows/0/code").asString());
    }
    @Test void absentOriginalSuspendsReversal() {
        var r=line("A").put("event_type","REVERSAL").put("reversal_ref","Z")
            .put("updated_at","2027-04-01T00:00:00Z").put("received_at","2027-04-01T00:01:00Z");
        assertEquals("E104",check(r).at("/rows/0/code").asString());
    }
}

package com.iscp.dp.workflow;

import java.util.*;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import static com.iscp.dp.workflow.PlanningFixtures.JSON;

class PlanningInputTest {
    @Test void dp01003ChannelKeyLimit() {
        var schema=new PlanningInput("channel:","DP-13-001","transaction_line channel_key day_key store_id transaction_type channel_id");
        var line=JSON.createObjectNode().put("k02","渠".repeat(64));
        assertEquals(64,schema.normalize(line).get("channel_key").asString().length());
        assertThrows(IllegalArgumentException.class,()->schema.normalize(line.put("k02","渠".repeat(65))));
    }

    @Test void matchHistoricalSnapshot() {
        var document=Map.of("单位","台","rows",Arrays.asList(0,null,true),"note","换行\n");
        assertEquals("242470875249e0647947369677acb7c99d9da8bfb3b04c313631454283d49fa1",SnapshotDigest.digest(document));
    }
}

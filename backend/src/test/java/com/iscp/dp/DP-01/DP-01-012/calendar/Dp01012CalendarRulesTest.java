package com.iscp.dp.dp01.dp01012.calendar;

import java.math.BigDecimal;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import static org.junit.jupiter.api.Assertions.*;
import static com.iscp.dp.workflow.PlanningFixtures.*;

class Dp01012CalendarRulesTest {
    @ParameterizedTest
    @ValueSource(strings={"0","1","0.00000001","999999999999999999.99999999"})
    void conserveWeeklyQuantity(String qty) {
        var inputs=JSON.createArrayNode();
        inputs.addObject().put("source_ref","S01").put("business_date","2027-04-01")
            .put("bu","MBG").put("mfg_week","2027-W13").put("fiscal_month","A")
            .put("location","DC-CN").put("days_a","1").put("days_b","2").put("week_qty",qty);
        var report=evaluate("DP-01-012",new Dp01012CalendarRules(),"""
            {"first_week":"2027-03-29","weeks":1,"bu":"MBG",
             "locations":{"DC-CN":{"zone":"Asia/Shanghai","off":["2027-03-29","2027-03-30"],"extra":[]}},
             "periods":[{"start":"2027-03-01","end":"2027-04-01","month":"A","quarter":"Q1","open":true},
                        {"start":"2027-04-01","end":"2027-05-01","month":"B","quarter":"Q2","open":true}]}
            ""","{\"warehouses\":[\"DC-CN\"]}",inputs);
        assertEquals(1,report.get("passed").asInt());
        var row=report.get("rows").get(0);
        var slices=row.get("fiscal_slice");
        var sum=slices.valueStream().map(s->new BigDecimal(s.get("quantity").asString())).reduce(BigDecimal.ZERO,BigDecimal::add);
        assertEquals(0,sum.compareTo(new BigDecimal(qty)));
        if(qty.equals("1")) assertEquals("0.33333333及0.66666667",row.get("result_value").asString());
    }
}

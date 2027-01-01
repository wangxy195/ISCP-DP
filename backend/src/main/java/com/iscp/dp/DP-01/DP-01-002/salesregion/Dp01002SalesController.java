package com.iscp.dp.dp01.dp01002.salesregion;

import com.iscp.dp.workflow.CheckController;
import com.iscp.dp.workflow.PlanningSource;
import java.util.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/dp/v1/features/dp01002")
public class Dp01002SalesController extends CheckController {
    public Dp01002SalesController(JdbcTemplate db) {
        super(db, "DP-01-002", "", "sku",
            "DP-15-001", "country_code region_code sku_code day_key sales_region launch_date demand_date channel dc",
            "WAVE-E1", "可售", Dp01002SalesRules::new);
    }

    @Override
    protected ArrayNode lines(PlanningSource source,ObjectNode body,ObjectNode doc,String region) {
        var rows=super.lines(source,body,doc,region);
        for (var row:rows) {
            String area=row.path("sales_region").asString(),code=row.path("region_code").asString();
            ensure((area.isEmpty() || area.equals(region)) && (code.isEmpty() || code.equals("DEMO2") || code.equals(region)),"E101");
        }
        return rows;
    }

    @Override
    protected String differenceColumns() {
        return "country region sku day first last channel previous result_value source_ref";
    }

    @Override
    protected String publicationPath() { return "matrix"; }

    @Override
    protected JsonNode content(JsonNode rows) {
        var result=JSON.createArrayNode();
        for (var row:rows) if (row.path("sale_eligible").asBoolean(false)) result.add(row);
        return result;
    }
}

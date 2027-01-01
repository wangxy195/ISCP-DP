package com.iscp.dp.dp01.dp01004.customer;

import java.util.*;
import tools.jackson.databind.JsonNode;
import com.iscp.dp.workflow.PlanningCommandController;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/dp/v1/features/dp01004")
public class Dp01004CustomersController extends PlanningCommandController {
    public Dp01004CustomersController(JdbcTemplate db) {
        super(db, "DP-01-004", "customer:", "sold_to_id group_id period",
            "DP-13-001", "sold_to_id group_key period group_id child_a child_b group_target unit");
    }

    @Override
    protected Object project(JsonNode row,List<String> allowed) {
        if (allowed.isEmpty()) return row;
        var children=new ArrayList<JsonNode>();
        var total=java.math.BigDecimal.ZERO;
        for (var child:row.path("children")) {
            if (allowed.contains(child.path("id").asString())) {
                children.add(child);
                total=total.add(new java.math.BigDecimal(child.path("quantity").asString()));
            }
        }
        if (children.isEmpty()) return null;
        Map<String,Object> safe=new LinkedHashMap<>();
        for (String field:"sold_to_id group_id period day unit source_ref source_id snapshot path".split(" "))
            safe.put(field,row.get(field));
        safe.putAll(Map.of("code","","field","","reason","","rule","R03","children",children,
            "coverage",children.size(),"partial",true,"result_value",total.stripTrailingZeros().toPlainString()));
        return safe;
    }
}

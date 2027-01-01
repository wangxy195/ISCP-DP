package com.iscp.dp.dp01.dp01004.customer;

import java.util.*;
import tools.jackson.databind.JsonNode;
import com.iscp.dp.workflow.CheckController;
import tools.jackson.databind.node.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/dp/v1/features/dp01004")
public class Dp01004CustomersController extends CheckController {
    public Dp01004CustomersController(JdbcTemplate db) {
        super(db, "DP-01-004", "customer:", "sold_to_id group_id period",
            "DP-13-001", "sold_to_id group_key period group_id child_a child_b group_target unit",
            "CU-01", "集团量", Dp01004CustomersRules::new);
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

    @Override
    protected void groups(List<tools.jackson.databind.node.ObjectNode> rows,tools.jackson.databind.node.ObjectNode result) {
        var buckets=new LinkedHashMap<List<String>,Map<String,java.math.BigDecimal>>();
        var invalid=new HashSet<List<String>>();
        for (var row:rows) {
            var key=key(row,"group_id period unit");
            var values=buckets.computeIfAbsent(key,k->new HashMap<>());
            if (truth(row,"code")) invalid.add(key);
            for (var child:row.path("children"))
                values.put(child.get("id").asString(),new java.math.BigDecimal(child.get("quantity").asString()));
        }
        var groups=result.putArray("groups");
        buckets.forEach((key,values)->{
            var group=groups.addObject().put("group_id",key.get(0)).put("period",key.get(1)).put("unit",key.get(2));
            if (invalid.contains(key)) group.putNull("coverage").putNull("quantity");
            else group.put("coverage",values.size()).put("quantity",values.values().stream()
                .reduce(java.math.BigDecimal.ZERO,java.math.BigDecimal::add).stripTrailingZeros().toPlainString());
        });
    }

    @Override
    protected String differenceColumns() {
        return "sold_to_id group_id period day unit children coverage group_target result_value previous cross_group reason source_ref source_id upstream snapshot";
    }

    @Override
    protected String publicationPath() { return "nodes"; }

    @Override
    protected JsonNode content(JsonNode rows) {
        var result=JSON.createArrayNode();
        for (var row:rows) for (var child:row.path("children")) {
            var node=result.addObject();
            for (String name:"sold_to_id group_id period day unit source_ref channel_id".split(" ")) node.set(name,row.get(name));
            node.set("customer_id",child.get("id"));
            node.set("quantity",child.get("quantity"));
        }
        return result;
    }
}

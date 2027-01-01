package com.iscp.dp.workflow;

import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.*;

public final class PlanningFixtures {
    public static final JsonMapper JSON=JsonMapper.builder().build();

    public static ObjectNode evaluate(String feature,PlanningRules rules,String config,String upstream,ArrayNode inputs) {
        var parent=new PlanningSource("S",1,"V08","MASTER",(ObjectNode)JSON.readTree(upstream),true,"h",null);
        var source=new PlanningSource("BASE",1,"V08","MASTER",(ObjectNode)JSON.readTree(config),true,"h",parent);
        return rules.evaluate(null,feature,"MBG-DEMO","CN-E",source,inputs,false,JSON.createArrayNode());
    }
}

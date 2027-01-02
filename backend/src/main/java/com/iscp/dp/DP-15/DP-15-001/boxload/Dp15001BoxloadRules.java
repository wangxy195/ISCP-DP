package com.iscp.dp.dp15.dp15001.boxload;

import com.iscp.dp.workflow.PlanningRules;
import java.math.BigDecimal;
import java.util.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.ObjectNode;

final class Dp15001BoxloadRules extends PlanningRules {
    private final Map<String,List<JsonNode>> paths=new HashMap<>();
    private String scope,period,layer,mode,load;
    private final Map<String,JsonNode> priorRows=new HashMap<>();
    Dp15001BoxloadRules() {}
    @Override protected void prepare() {
        scope=cfg.path("subgeo").asString(); period=cfg.path("forecast_period").asString();
        layer=cfg.path("product_level").asString(); mode=cfg.path("load_mode").asString();
        load=cfg.path("load_id").asString();
        if (prior!=null) for (var old:prior) priorRows.put(key(old),old);
        for (var path:cfg.path("paths")) {
            paths.computeIfAbsent(path.path("model_code").asString(),k->new ArrayList<>()).add(path);
            paths.computeIfAbsent(path.path("mtm").asString(),k->new ArrayList<>()).add(path);
        }
    }
    @Override protected void resolve(ObjectNode row,ObjectNode raw) {
        normalize(row,raw,"subgeo object_code forecast_period","CN-E","MA","2027-04");
        copy(row,raw,"cto_qty mtm_qty product_level");
        set(row,"snapshot",source.snapshot(),"upstream",cfg.get("upstream"),"unit",cfg.get("unit"),
            "cutoff",cfg.get("cutoff"),"load_id",load,"load_mode",mode);
        required(raw,"source_ref business_date subgeo object_code forecast_period cto_qty mtm_qty product_level",
            "请填写来源引用、SUBGEO、对象编码、期间、CTO总量、MTM构成量和计量层");
        var retained=priorRows.get(key(row));
        if (!str(row,"subgeo").equals(scope) || !str(row,"forecast_period").equals(period)) {
            check(retained!=null,"E103","subgeo","行范围与装载声明不一致");
            check(retained.path("raw").equals(raw),"E103","source_ref","只能保留范围外已核对行，不可从当前批次修改");
            row.setAll(((ObjectNode)retained).deepCopy());
            return;
        }
        check(Set.of("CTO","MTM").contains(layer) && str(row,"product_level").equals(layer),"E104","product_level",
            "来源未声明有效计量层，父子范围重叠时挂起");
        check(Set.of("FULL","INCREMENTAL").contains(mode),"E109","load_mode","装载模式无效");
        for (String field:List.of("cto_qty","mtm_qty")) {
            validateQuantity(row,field);
            var value=new BigDecimal(str(raw,field));
            check(value.signum()>=0,"E109",field,"数量不得为负");
            row.put(field,number(value));
        }
        var matches=paths.getOrDefault(str(row,"object_code"),List.of());
        check(!matches.isEmpty(),"E104","object_code","对象不在有效的 DP-01-001 发布层级中");
        var first=matches.getFirst();
        String family=first.path("family").asString();
        for (var path:matches) check(family.equals(path.path("family").asString()),"E103","object_code",
            "同一CTO编码映射到多个family，来源需拆分");
        boolean parent=matches.stream().anyMatch(p->str(p,"model_code").equals(str(row,"object_code")));
        boolean leaf=matches.stream().anyMatch(p->str(p,"mtm").equals(str(row,"object_code")));
        if (layer.equals("CTO")) check(parent,"E104","object_code","CTO层未映射");
        else check(leaf,"E104","object_code","MTM层未映射");
        if (layer.equals("CTO")) {
            check(new BigDecimal(str(row,"mtm_qty")).compareTo(new BigDecimal(str(cfg,"included_mtm_qty")))==0,
                "E103","mtm_qty","已含MTM构成量与来源声明不符");
        }
        String selected=layer.equals("CTO")?"cto_qty":"mtm_qty";
        var total=new BigDecimal(str(row,selected));
        set(row,"box_total",number(total),"model_code",str(first,"model_code"),"family",family,"mtm",str(first,"mtm"));
        row.set("included_ref",cfg.path("included_ref").deepCopy());
        row.put("cross_level",layer.equals("CTO") && new BigDecimal(str(row,"mtm_qty")).signum()>0);
        row.put("decision",layer.equals("CTO") && new BigDecimal(str(row,"mtm_qty")).signum()>0?
            "计入CTO，MTM仅作构成证据":"按声明计量层计入");
        row.put("rule","R03");
        row.put("result_value",number(total));
    }
    private static String key(JsonNode row) {
        return str(row,"subgeo")+"\u001f"+str(row,"object_code")+"\u001f"+str(row,"forecast_period");
    }
    @Override protected void finish() {
        for (var group:groups("subgeo family forecast_period",r->!has(r,"code"))) {
            if (group.size()>1) {
                var levels=group.stream().map(r->str(r,"product_level")).distinct().count();
                if (levels>1) conflict(group,"product_level","同一family和期间同时装载CTO与MTM，父子范围不得叠加");
            }
        }
        sort("subgeo object_code forecast_period");
    }
}

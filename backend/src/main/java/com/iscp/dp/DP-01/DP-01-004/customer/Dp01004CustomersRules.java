package com.iscp.dp.dp01.dp01004.customer;

import com.iscp.dp.workflow.PlanningRules;
import java.util.*;
import java.time.*;
import java.math.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.*;

final class Dp01004CustomersRules extends PlanningRules {
    @Override protected void reject(ObjectNode r,String code,String field,String reason) {
        super.reject(r,code,field,reason);
        r.putNull("coverage").putArray("children");
    }

    @Override protected void resolve(ObjectNode r,ObjectNode raw) {
        String day=str(r,"day");
        normalize(r,raw,"sold_to_id group_id period","001",str(raw,"group_id"),day.substring(0,Math.min(7,day.length())));
        set(r,"unit",raw.get("unit"),"snapshot",source.snapshot(),"upstream",source.upstream().id(),
            "channel_id",cfg.get("channel"),"cross_group",false,"group_target",null);
        required(raw,"source_ref business_date sold_to_id group_key period group_id child_a child_b","请补齐来源、业务键及两项子户量");
        check(date(day),"E109","business_date","目标日须为 YYYY-MM-DD");
        check(day.substring(0,7).equals(str(r,"period")),"E109","period","期间与目标日不匹配");
        check(raw.get("unit").equals(cfg.get("unit")),"E109","unit","来源计量单位不一致");
        for (String k:List.of("child_a","child_b","group_target")) {
            if (k.equals("group_target") && !has(raw,k)) continue;
            check(str(raw,k).matches("[0-9]{1,18}(?:[.][0-9]{1,8})?"),"E109",k,"请输入非负数量，小数不超过八位");
        }
        String sold=str(r,"sold_to_id");
        var paths=effective(cfg.path("sold_to").path(sold),day);
        set(r,"matches",paths);
        check(!paths.isEmpty(),"E104","sold_to_id","目标日无有效售达方路径");
        var ids=new TreeSet<String>();
        for (var p:paths) ids.add(at(p,2));
        ids.add(str(r,"group_id"));
        if (!str(raw,"group_key").equals("DEMO2")) ids.add(str(raw,"group_key"));
        if (ids.size()>1) set(r,"cross_group",true,"groups",ids);
        check(ids.size()==1,"E103","group_id","售达方跨集团冲突，请核对目标日和集团");
        var children=cfg.path("children").path(sold);
        check(paths.size()==1 && children.size()==2 && !children.get(0).equals(children.get(1)),
            "E104","sold_to_id","路径重叠或子户未唯一配置");
        BigDecimal a=new BigDecimal(str(raw,"child_a")),b=new BigDecimal(str(raw,"child_b"));
        set(r,"path",paths.getFirst(),"coverage",2,"result_value",number(a.add(b)),"children",
            List.of(obj("id",children.get(0),"quantity",number(a)),obj("id",children.get(1),"quantity",number(b))));
        if (has(raw,"group_target")) set(r,"rule","R04","warning","W201","group_target",number(new BigDecimal(str(raw,"group_target"))),
            "reason","集团目标仅作对照，已排除父行");
    }

    @Override protected void finish() {
        Map<List<String>,List<ObjectNode>> children=new HashMap<>();
        for (var row:rows) for (var child:row.path("children"))
            children.computeIfAbsent(List.of(str(child,"id"),str(row,"period")),k->new ArrayList<>()).add(row);
        var sold=groups("sold_to_id period",r->Set.of("","E103").contains(str(r,"code")));
        for (var group:children.values()) duplicate(group,"customer_id");
        for (var group:sold) duplicate(group,"sold_to_id");
        refs("同键异值，保留来源待核对");
        sort("period sold_to_id");
    }

    private void duplicate(List<ObjectNode> group,String field) {
        var ids=group.stream().map(r->str(r,"group_id")).distinct().sorted().limit(10).toList();
        if (ids.size()>1) for (var row:group) set(row,"groups",ids,"cross_group",true);
        conflict(group,field,ids.size()>1?"同期间售达方跨集团冲突":"同键异值，保留来源待核对");
    }
}

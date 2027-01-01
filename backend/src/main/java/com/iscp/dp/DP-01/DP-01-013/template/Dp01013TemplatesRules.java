package com.iscp.dp.dp01.dp01013.template;

import com.iscp.dp.workflow.PlanningRules;
import java.util.*;
import java.time.*;
import java.math.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.*;

final class Dp01013TemplatesRules extends PlanningRules {
    private static final String KEY="bu template_id rule_item";
    private static final List<String> LAYERS=List.of("category_window","bu_window","default_window");
    private static final Map<String,String> LABEL=Map.of("category_window","品类","bu_window","BU","default_window","公共模板");
    protected void resolve(ObjectNode r,ObjectNode raw) {
        normalize(r,raw,KEY,"MBG","STANDARD","WINDOW");
        var policy=source.upstream();
        set(r,"snapshot",policy.id(),"override_ref","");
        var trail=r.putArray("trail");
        required(raw,"source_ref business_date bu template_id rule_item default_window","请补齐来源、日期、业务键和默认窗");
        var catalog=cfg.path("templates").path(str(r,"template_id"));
        String item=str(r,"rule_item"),day=str(r,"day");
        check(str(r,"bu").equals(str(cfg,"bu")),"E101","bu","组织不在授权范围");
        check(catalog.isObject(),"E104","template_id","模板未登记");
        check(contains(cfg.path("rules"),item)||contains(cfg.path("items"),item),"E104","rule_item","规则项未登记");
        for(String k:List.of("business_date","valid_from","valid_to"))
            check(!has(raw,k)||date(str(raw,k)),"E109",k,"日期格式应为 YYYY-MM-DD");
        var periods=active(policy.upstream().config().path("segments"),day);
        check(periods.size()==1 && policy.config().path("first").has(str(periods.getFirst(),"id")),"E104","business_date","未获得唯一有效冻结截面");
        var segment=periods.getFirst();
        String start=has(raw,"valid_from")?str(raw,"valid_from"):day,end=has(raw,"valid_to")?str(raw,"valid_to"):str(segment,"end");
        check(between(day,start,end)&&start.compareTo(str(segment,"start"))>=0 && end.compareTo(str(segment,"end"))<=0,
            "E109","valid_from","有效期须覆盖业务日且不得跨越冻结截面");
        set(r,"product_line",catalog.get("line"),"mode",catalog.get("mode"),"valid_from",start,"valid_to",end,
            "requires_mbg",has(catalog,"pcg")||item.equals("PCG-WINDOW"),"segment",segment.get("id"));
        copy(r,policy.config(),"unit batch");
        for(String field:LAYERS) {
            String level=LABEL.get(field);
            String value=switch(str(raw,field)) {
                case "","空" -> "未配置";
                case "禁用" -> "明确禁用";
                default -> str(raw,field);
            };
            check(value.matches("[1-9][0-9]*周|未配置|明确禁用|清空继承"),"E109",field,"请输入正整数周数、未配置、明确禁用或清空继承");
            r.put(field,value);
            String outcome=has(r,"override_ref")?"上层值未采用":value.equals("未配置")?"继续继承":"命中";
            if(outcome.equals("命中")) set(r,"override_ref",level,"result_value",value);
            trail.add(obj("level",level,"value",value,"outcome",outcome,"source_ref",r.get("source_ref")));
        }
        check(has(r,"override_ref"),"E104","default_window","所有层均未配置，无法确定生效窗");
    }
    protected void reject(ObjectNode r,String code,String field,String reason) {
        super.reject(r,code,field,reason);
        if(code.equals("E103")) set(r,"rule","R04","override_ref","");
    }
    // Keep the two furthest endpoints with distinct values in each direction.
    private void overlaps(List<ObjectNode> group) {
        group.sort(Comparator.comparing(r->str(r,"valid_from")));
        for(boolean backwards:List.of(false,true)) for(String field:LAYERS) {
            String start=backwards?"valid_to":"valid_from",end=backwards?"valid_from":"valid_to";
            var best=new ArrayList<ObjectNode>();
            Comparator<ObjectNode> order=Comparator.comparing(r->str(r,end));
            for(var r:backwards?group.reversed():group) {
                for(var other:best) if((backwards?-1:1)*str(other,end).compareTo(str(r,start))>0 && !r.get(field).equals(other.get(field))) {
                    conflict(r.get("row").asInt()<other.get("row").asInt()?List.of(r,other):List.of(other,r),field,
                        LABEL.get(field)+"层有效期重叠且取值不一致，禁止激活");
                    break;
                }
                best.add(r);
                best.sort(backwards?order:order.reversed());
                var first=best.getFirst();
                best.subList(1,best.size()).removeIf(v->v.get(field).equals(first.get(field)));
                if(best.size()>2) best.removeLast();
            }
        }
    }
    protected void finish() {
        var groups=groups(KEY,r->!has(r,"code"));
        refs("同一来源行存在不同记录");
        for(var group:groups) if(group.size()>1) overlaps(group);
        sort(KEY+" day");
        report.put("requires_mbg",rows.stream().anyMatch(r->has(r,"requires_mbg")) || prior.valueStream().anyMatch(r->has(r,"requires_mbg")));
        impact("source_ref","source_hash raw");
    }
}

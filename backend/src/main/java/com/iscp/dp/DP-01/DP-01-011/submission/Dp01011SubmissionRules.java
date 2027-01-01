package com.iscp.dp.dp01.dp01011.submission;

import com.iscp.dp.workflow.PlanningRules;
import java.util.*;
import java.time.*;
import java.math.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.*;

final class Dp01011SubmissionRules extends PlanningRules {
    protected void resolve(ObjectNode r,ObjectNode raw) {
        normalize(r,raw,"cycle_id level_id responsibility","2027-04","MODEL","E1");
        copy(r,raw,"plan_level submit_level child_count mode");
        r.put("snapshot",source.upstream().id());
        required(raw,"source_ref business_date cycle_id level_id responsibility plan_level submit_level child_count","请补齐来源、业务日、责任范围和层级参数");
        String day=str(r,"day"),cycle=str(r,"cycle_id"),level=str(r,"level_id");
        check(date(day),"E109","business_date","业务日格式应为 YYYY-MM-DD");
        var periods=active(source.upstream().config().path("segments"),day);
        check(periods.size()==1 && day.substring(0,7).equals(cycle),"E104","cycle_id","业务日须匹配唯一有效的月度周期");
        var range=cfg.path("ranges").path(str(r,"responsibility"));
        check(range.isObject(),"E104","responsibility","当前周期截面无该责任范围");
        copy(r,range,"customer machine configs");
        set(r,"segment",periods.getFirst().get("id"),"batch","FB-"+cycle);
        check(str(r,"plan_level").equals("SKU") && str(r,"submit_level").equals(Map.of("MODEL","机型","CUSTOMER","客户").get(level)),
            "E109","submit_level","请核对 SKU 计划层及提报层编码");
        check(has(range,"configs") && str(r,"child_count").equals(Integer.toString(range.get("configs").size())),"E109","child_count","下属配置数须与来源的分解引用一致");
        check(Set.of("计量","只读汇总").contains(str(r,"mode")),"E109","mode","仅支持计量或只读汇总");
        r.put("unit",cycle+"/"+str(r,"customer")+(level.equals("MODEL")?"/"+str(r,"machine"):""));
        var roles=List.of("submitter","auditor");
        for(String k:roles) r.set(k,raw.hasNonNull(k)?raw.get(k):range.has(k)?range.get(k):cfg.get(k));
        for(String k:roles) if(!has(r,k)||!contains((range.has(k+"s")?range:cfg).path(k+"s"),str(r,k))) {
            set(r,"rule","R04","escalate_to",cfg.get("escalate_to"));
            reject(r,has(r,k)?"E101":"E102",k,(k.equals("submitter")?"主报人":"审核人")+"空缺或无权，须升级");
            return;
        }
        if(r.get("submitter").equals(r.get("auditor"))) {
            set(r,"rule","R04","escalate_to",cfg.get("escalate_to"));
            reject(r,"E109","auditor","审核人与主报人相同，须升级");
            return;
        }
        r.put("result_value",str(r,"mode").equals("计量")?"1":"0");
    }
    private Map<List<String>,ObjectNode> index(List<ObjectNode> group,String fields) {
        var map=new LinkedHashMap<List<String>,ObjectNode>();
        for(var r:group) map.put(key(r,fields),r);
        return map;
    }
    protected void finish() {
        var groups=groups("cycle_id customer",r->!has(r,"code")&&str(r,"mode").equals("计量"));
        refs("同一来源存在不同记录");
        for(var group:groups) {
            var levels=index(group,"level_id");
            var units=new LinkedHashMap<String,List<ObjectNode>>();
            for(var r:group) units.computeIfAbsent(str(r,"unit"),k->new ArrayList<>()).add(r);
            for(var items:units.values()) {
                boolean parents=levels.size()>1;
                var examples=parents?levels:index(items,"submitter auditor");
                if(examples.size()==1) {
                    for(var r:items.subList(1,items.size())) if(!has(r,"code"))
                        set(r,"merged_into",items.getFirst().get("source_ref"),"result_value","0");
                    continue;
                }
                for(var r:items) {
                    var current=key(r,parents?"level_id":"submitter auditor");
                    var other=examples.entrySet().stream().filter(e->!e.getKey().equals(current)).findFirst().orElseThrow().getValue();
                    int a=r.get("row").asInt(),b=other.get("row").asInt();
                    set(r,"rule","R04","overlap",true,"conflict",List.of(Math.min(a,b),Math.max(a,b)));
                    reject(r,"E103",parents?"submit_level":"responsibility",parents?"同客户父子层重复计量":"同一主报单元职责冲突");
                }
            }
        }
        sort("cycle_id responsibility");
        var escalations=report.putArray("escalations");
        for(var r:rows) {
            r.remove("conflict_count");
            if(has(r,"escalate_to")) escalations.add(obj("row",r.get("row"),"target",r.get("escalate_to"),"reason",r.get("reason")));
        }
        impact("source_ref","source_hash raw");
    }
}

package com.iscp.dp.dp09.dp09005.businessaudit;

import com.iscp.dp.workflow.PlanningRules;
import java.util.*;
import java.time.*;
import java.math.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.*;

final class Dp09005BusinessAuditRules extends PlanningRules {
    private static final String KEY="object_id revision request_no";
    private final Map<List<String>,JsonNode> actions=new HashMap<>();
    protected void prepare() {
        for(var action:cfg.path("actions")) {
            var k=key(action,KEY);
            var old=actions.get(k);
            if(!actions.containsKey(k)) actions.put(k,action);
            else if(old!=null && str(action,"status").equals("success")) {
                if(!str(old,"status").equals("success")) actions.put(k,action);
                else if(!old.equals(action)) actions.put(k,null);
            }
        }
    }
    protected void reject(ObjectNode r,String code,String field,String reason) {
        super.reject(r,code,field,reason);
        r.putNull("result_value");
    }
    protected void resolve(ObjectNode r,ObjectNode raw) {
        normalize(r,raw,KEY,"PLAN","R1","Q9");
        set(r,"result_value",null,"snapshot",source.upstream().id(),"cutoff",cfg.get("cutoff"),"master_snapshot",source.snapshot());
        required(raw,"source_ref business_date object_id revision request_no request_ref after_value","请补齐来源、业务键、请求引用及修改后值");
        check(str(r,"day").equals(str(cfg,"day")),"E104","business_date","业务日与截面不符");
        check(str(raw,"request_ref").equals(str(r,"request_no")),"E104","request_ref","请求号与来源请求不一致");
        var k=key(r,KEY);
        var action=actions.get(k);
        check(!actions.containsKey(k)||action!=null,"E103","request_no","来源截面同键异值，请核对来源动作");
        check(action!=null && str(action,"source_ref").equals(str(r,"source_ref")),"E104","source_ref","截止时点无匹配的来源动作");
        check(str(action,"status").equals("success"),"E104","request_no","失败尝试单独留存，不计入变更链");
        for(String f:List.of("audit_action","operator","change_reason","diff_ref"))
            check(has(action,f),"E102","audit_action","成功动作缺少操作者、动作、原因或受控引用");
        for(String f:List.of("before_value","after_value")) {
            validateQuantity(raw,f);
            var value=has(raw,f)?new BigDecimal(str(raw,f)):null;
            check(value==null?!action.hasNonNull(f):action.hasNonNull(f)&&value.compareTo(new BigDecimal(str(action,f)))==0,"E104",f,"与受控差异记录不一致");
            r.put(f,value==null?null:number(value));
        }
        copy(r,action,"operator principal change_reason occurred_at audit_action diff_ref");
        r.put("missing_before",!r.hasNonNull("before_value"));
        if(!r.hasNonNull("before_value")) r.put("reason","来源未记录修改前值，差量未核实");
        else r.put("result_value",number(new BigDecimal(str(r,"after_value")).subtract(new BigDecimal(str(r,"before_value")))));
    }
    protected void finish() { traceConflicts(KEY,"request_no","同一来源或业务键有冲突"); }
}

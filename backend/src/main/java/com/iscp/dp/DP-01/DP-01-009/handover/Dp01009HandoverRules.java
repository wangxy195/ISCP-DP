package com.iscp.dp.dp01.dp01009.handover;

import com.iscp.dp.workflow.PlanningRules;
import java.util.*;
import java.time.*;
import java.math.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.*;

final class Dp01009HandoverRules extends PlanningRules {
    @Override protected void resolve(ObjectNode r,ObjectNode raw) {
        normalize(r,raw,"person post data_scope","U1","PLAN","001");
        copy(r,raw,"outgoing successor handover_at");
        set(r,"orphan",false,"snapshot",source.upstream().id());
        for (String name:raw.propertyNames()) check(has(raw,name),"E102",name,"请补齐人员、岗位、范围和交接时间");
        String day=str(r,"day"),cut=str(r,"handover_at"),post=str(r,"post"),account=str(r,"data_scope");
        for (String k:List.of("business_date","handover_at")) {
            String value=str(raw,k);
            check(date(value) && between(value,str(cfg,"from"),str(cfg,"until")),"E109",k,"日期超出授权有效期或格式错误");
        }
        var node=cfg.path("posts").get(post);
        check(node!=null,"E104","post","岗位不在授权截面");
        check(account.equals(str(node,"customer")),"E101","data_scope","客户范围未授权");
        var paths=effective(source.upstream().config().path("sold_to").path(account),day);
        check(paths.size()==1,"E104","data_scope","客户范围无唯一有效路径");
        String old=str(node,"owner"),next=str(r,"successor");
        check(old.equals(str(r,"person")) && old.equals(str(r,"outgoing")),"E104","outgoing","原岗与在册主责不一致");
        check(!next.equals(old) && contains(node.get("eligible"),next),"E104","successor","接任人未获该岗位范围授权");
        String owner=day.compareTo(cut)>=0?next:old,approval=owner;
        if (owner.equals(str(node,"submitter"))) {
            approval=str(node,"backup");
            if (approval.equals(old) || approval.equals(owner) || approval.isEmpty()) approval=null;
            set(r,"rule","R04","reason","本人审批已挂起，"+(approval==null?"无独立审批人，待重新分派":"改派独立审批人 "+approval));
        }
        set(r,"result_value",owner,"group",at(paths.getFirst(),2),"signed_by",node.get("signed_by"),"orphan",approval==null,
            "grants",List.of(List.of(str(cfg,"from"),cut,old),List.of(cut,str(cfg,"until"),next)),
            "tasks",List.of(obj("id",post+"-SUB","kind","提报","owner",owner,"due",node.get("due"),"status","待办"),
                obj("id",post+"-REV","kind","审批","owner",approval,"due",node.get("due"),
                    "submitter",node.get("submitter"),"status",approval==null?"挂起":"待办")));
    }

    @Override protected void finish() {
        conflicts("post data_scope",r->!has(r,"code"),"post","同版授权冲突，保留来源待核对");
        refs("同版授权冲突，保留来源待核对");
        sort("post data_scope");
        if (!preview) for (var r:rows) if (!has(r,"code") && !str(r,"day").equals(str(cfg,"day")))
            reject(r,"E109","business_date","发布须使用授权截面的业务日");
    }
}

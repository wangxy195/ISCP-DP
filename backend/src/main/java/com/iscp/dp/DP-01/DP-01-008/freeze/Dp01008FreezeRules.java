package com.iscp.dp.dp01.dp01008.freeze;

import com.iscp.dp.workflow.PlanningRules;
import java.util.*;
import java.time.*;
import java.math.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.*;

final class Dp01008FreezeRules extends PlanningRules {
    private static final String KEY="version_type bucket role";
    protected void reject(ObjectNode r,String code,String field,String reason) {
        super.reject(r,code,field,reason);
        r.putArray("actions");
    }
    protected void resolve(ObjectNode r,ObjectNode raw) {
        normalize(r,raw,KEY,"工作版","B03","销售");
        r.put("snapshot",source.upstream().id());
        required(raw,"source_ref business_date version_type bucket role ordinal frozen applicant","补齐来源、业务键与冻结参数");
        check(date(str(r,"day")),"E109","business_date","业务日无效");
        var segments=active(source.upstream().config().path("segments"),str(r,"day"));
        check(segments.size()==1 && cfg.path("first").has(str(segments.getFirst(),"id")),"E104","business_date","缺少唯一有效的周期及首开放桶");
        String segment=str(segments.getFirst(),"id"),type=str(r,"version_type"),role=str(r,"role");
        int first=cfg.path("first").get(segment).asInt();
        set(r,"first_open","B%02d".formatted(first),"segment",segment);
        copy(r,cfg,"unit batch");
        check(Set.of("工作版","已确认","发布版").contains(type),"E109","version_type","未知版本状态");
        check(cfg.path("roles").has(role) && str(raw,"applicant").equals(role),"E101","applicant","申请人与授权角色不匹配");
        for(String field:List.of("ordinal","frozen")) {
            String v=str(raw,field);
            check(v.matches("0|[1-9][0-9]*") && (!field.equals("ordinal") || !v.equals("0")) &&
                new BigInteger(v).compareTo(BigInteger.valueOf(cfg.get("last").asInt()-first+1))<=0,
                "E109",field,"桶序从 1 开始，冻结桶数可为 0，均不得超过开放范围");
        }
        int n=Integer.parseInt(str(raw,"ordinal")),count=Integer.parseInt(str(raw,"frozen"));
        check(str(r,"bucket").equals("B%02d".formatted(first+n-1)),"E109","bucket","目标桶与首开放桶推算的桶序不一致");
        String band=n<=count?"冻结":n==count+1?"半冻结":"自由";
        set(r,"freeze_band",band,"ordinal",n,"frozen",count,"applicant",role,"exception",null,
            "restricted",!band.equals("自由"),"result_value","只读","actions",List.of());
        boolean writable=has(cfg.path("roles"),role);
        if(!type.equals("工作版")) set(r,"rule","R04","reason","已确认或发布的预测只读，修订须派生新工作版","actions",writable?List.of("derive"):List.of());
        else if(!writable) r.put("reason","角色无编辑权");
        else if(n<=count) r.put("reason","目标桶位于冻结窗口内");
        else if(n==count+1) r.put("reason","半冻结须限定对象、数量和到期时间，经独立复核后生效");
        else set(r,"result_value","可编辑","reason","工作版自由桶且角色有编辑权","actions",List.of("edit"));
        if(!has(raw,"object_id") && !has(raw,"quantity") && !has(raw,"expires_at")) return;
        check(writable && n==count+1 && type.equals("工作版"),"E109","object_id","仅半冻结工作版可申请例外");
        check(str(raw,"object_id").equals(str(cfg,"unit")),"E109","object_id","例外对象必须为当前提报单元");
        check(str(raw,"quantity").matches("[1-9][0-9]{0,8}"),"E109","quantity","例外数量须为正整数，最多九位");
        try {
            var expiry=timestamp(str(raw,"expires_at"));
            boolean valid=db.queryForObject("SELECT now() < ? AND ? <= expires FROM dp.sale_source WHERE id=? AND model=? AND region=?",
                Boolean.class,expiry,expiry,source.id(),scope,region);
            if(!valid) throw new DateTimeException("expiry");
            set(r,"exception",obj("object_id",raw.get("object_id"),"quantity",Integer.parseInt(str(raw,"quantity")),"expires_at",iso(expiry)),
                "actions",List.of("limited_edit"),"result_value","限额编辑");
        } catch(DateTimeException e) { reject(r,"E109","expires_at","到期时间须带时区、晚于当前时间且不超过来源有效期"); }
    }
    protected void finish() {
        var cells=groups(KEY,r->!has(r,"code"));
        for(var group:groups("version_type role",r->!has(r,"code")))
            if(group.stream().map(r->key(r,"segment frozen")).distinct().count()>1)
                conflict(group,"frozen","同一版本类型和角色不得混用周期截面或冻结桶数");
        for(var cell:cells) conflict(cell,"bucket","同版来源或冻结单元冲突");
        refs("同版来源或冻结单元冲突");
        sort(KEY);
        impact(KEY,"source_ref day version_type bucket role applicant ordinal frozen first_open freeze_band result_value restricted reason actions exception unit batch segment snapshot source_id source_hash");
    }
}

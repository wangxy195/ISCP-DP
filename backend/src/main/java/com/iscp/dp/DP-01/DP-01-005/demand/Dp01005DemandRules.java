package com.iscp.dp.dp01.dp01005.demand;

import com.iscp.dp.workflow.PlanningRules;
import java.util.*;
import java.time.*;
import java.math.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.*;

final class Dp01005DemandRules extends PlanningRules {
    private static final Map<String,String> KINDS=Map.of("总量","总量","增量","增量","未含增量","增量","已含增量","增量",
        "参考","参考","订单","订单","已接订单","订单");
    private final Map<String,String> codes=new HashMap<>();

    @Override protected void prepare() {
        cfg.path("types").properties().forEach(e->codes.put(e.getValue().asString(),e.getKey()));
    }

    @Override protected void reject(ObjectNode r,String code,String field,String reason) {
        super.reject(r,code,field,reason);
        r.putNull("contribution").putNull("order_quantity");
    }

    private static boolean numeric(String text) { return text.matches("[0-9]{1,18}(?:[.][0-9]{1,8})?"); }

    @Override protected void resolve(ObjectNode r,ObjectNode raw) {
        var up=source.upstream().config();
        String measure=str(raw,"measure_kind"),kind=KINDS.get(measure),day=str(r,"day");
        normalize(r,raw,"origin demand_type unit","PLAN",kind==null?measure:codes.getOrDefault(kind,measure),"箱");
        set(r,"base_unit",cfg.get("base_unit"),"measure_kind",null,"unknown",false,"snapshot",up.get("snapshot"),
            "upstream",source.upstream().id());
        required(raw,"source_ref business_date origin demand_type unit quantity units_per_box measure_kind","补齐来源、需求键和计量字段");
        check(date(day),"E109","business_date","业务日须为 YYYY-MM-DD");
        check(contains(up.get("sources"),str(r,"origin")),"E104","origin","来源不在导入截面");
        check(numeric(str(raw,"quantity")),"E109","quantity","原量须为非负十进制数，最多八位小数");
        var rates=effective(cfg.path("conversions").path(str(r,"unit")),day);
        if (rates.size()!=1 || !numeric(at(rates.getFirst(),2)) || new BigDecimal(at(rates.getFirst(),2)).signum()<=0) {
            set(r,"rule","R04","matches",rates);
            reject(r,"E109","unit","无唯一有效换算，禁止默认一箱一件");
            return;
        }
        r.set("conversion",rates.getFirst());
        BigDecimal factor=new BigDecimal(at(rates.getFirst(),2)),qty=new BigDecimal(str(raw,"quantity"));
        String multiplier=str(raw,"units_per_box");
        if (!numeric(multiplier) || new BigDecimal(multiplier).compareTo(factor)!=0) {
            r.put("rule","R04");
            reject(r,"E109","units_per_box","输入系数与生效换算不一致");
            return;
        }
        String pieces=number(qty.multiply(factor)),type=str(r,"demand_type");
        set(r,"converted",pieces,"quantity",number(qty),"factor",number(factor));
        if (kind==null || !cfg.path("types").has(type)) {
            r.put("unknown",true);
            reject(r,"E104","demand_type","未识别需求类型或计量属性，禁止采用");
            return;
        }
        check(kind.equals(str(cfg.get("types"),type)),"E104","measure_kind","计量属性与需求类型不匹配");
        r.put("measure_kind",kind);
        boolean included=has(raw,"included") || measure.equals("已含增量");
        check(!included || (kind.equals("增量") && !measure.equals("未含增量")),"E104","included","只有已含增量可以关联总量");
        String ref=str(raw,"parent_ref");
        if (included) {
            check(!ref.isEmpty(),"E102","parent_ref","已含增量必须引用上层总量");
            var parent=up.path("totals").path(ref);
            check(!parent.isMissingNode() && str(parent,"origin").equals(str(r,"origin")) && day.equals(str(parent,"day"))
                && str(parent,"unit").equals(str(r,"base_unit")) && !ref.equals(str(r,"source_ref"))
                && new BigDecimal(str(parent,"quantity")).compareTo(new BigDecimal(pieces))>=0,
                "E104","parent_ref","上层总量引用、来源、业务日或数量不匹配");
            set(r,"parent_ref",ref,"parent",parent,"reason","已含在上层总量中，不重复计量");
        } else {
            check(ref.isEmpty(),"E104","parent_ref","仅已含增量可填写上层总量引用");
            if (kind.equals("参考")) r.put("reason","仅供参考，贡献为零");
            if (kind.equals("订单")) r.put("reason","已接订单单列，等待下游去重");
        }
        set(r,"result_value",pieces,"included",included,"order_quantity",kind.equals("订单")?pieces:"0",
            "contribution",!included && Set.of("总量","增量").contains(kind)?pieces:"0");
    }

    @Override protected void finish() {
        conflicts("origin demand_type unit day",r->!"E102".equals(str(r,"code")),"demand_type","同键异值，保留来源待核对");
        refs("同键异值，保留来源待核对");
        sort("day origin demand_type unit");
    }
}

package com.iscp.dp.dp02.dp02004.independent;

import com.iscp.dp.workflow.PlanningRules;
import java.math.BigDecimal;
import java.time.*;
import java.util.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.ObjectNode;

/** One effective revision per source line, product, customer and week. */
final class Dp02004IndependentRules extends PlanningRules {
    private static final String KEY="source_line product_code customer_code demand_week";
    private static final String VALUES="day old_qty new_qty derived parent_ref event_type reversal_ref";
    private int duplicates;

    @Override protected void resolve(ObjectNode row,ObjectNode raw) {
        copy(row,raw,KEY+" old_qty new_qty derived parent_ref change_seq event_type reversal_ref updated_at received_at");
        set(row,"snapshot",source.upstream().id(),"unit",cfg.get("unit"),"cutoff",cfg.get("cutoff"));
        if ("是".equals(str(raw,"derived")) || has(raw,"parent_ref")) {
            set(row,"rule","R04","derived_rejected",true);
            throw new Rejected("E109","parent_ref","拒收 BOM 派生行，派生父项 "+(has(raw,"parent_ref")?str(raw,"parent_ref"):"未提供，请补录"));
        }
        required(raw,"source_ref business_date "+KEY+" change_seq event_type derived","补齐来源引用、业务日、四项业务键、修订序号及派生标志");
        check("否".equals(str(raw,"derived")),"E109","derived","派生标志限是或否");
        row.put("derived_rejected",false);
        check(str(raw,"change_seq").matches("[1-9][0-9]{0,8}"),"E109","change_seq","修订序号须为正整数，最多九位");
        check(date(str(row,"day")),"E109","business_date","业务发生日无效");
        var cutoff=OffsetDateTime.parse(str(cfg,"cutoff"));
        check(!LocalDate.parse(str(row,"day")).isAfter(cutoff.atZoneSameInstant(ZoneId.of("Asia/Shanghai")).toLocalDate()),
            "E105","business_date","发生日晚于截面，须派生重述版");
        boolean reversal="REVERSAL".equals(str(raw,"event_type"));
        if (has(raw,"updated_at") || has(raw,"received_at") || seq(row)>1 || reversal) {
            required(raw,"updated_at received_at","修订与冲销须提供来源更新和接收时间");
            for (String field:List.of("updated_at","received_at")) {
                try { timestamp(str(raw,field)); }
                catch (DateTimeException ex) { throw new Rejected("E109",field,"请提供带时区的时间"); }
            }
            var received=timestamp(str(raw,"received_at"));
            check(!timestamp(str(raw,"updated_at")).isAfter(received),"E109","received_at","接收不得早于来源更新");
            check(!received.isAfter(cutoff),"E105","received_at","晚到记录须派生重述版");
        }
        if (reversal) required(raw,"reversal_ref","冲销须指定原修订引用");
        else check("REVISION".equals(str(raw,"event_type"))&&!has(raw,"reversal_ref"),"E109","event_type","仅支持修订或冲销");
        required(raw,"old_qty new_qty","请提供原版量和新版量");
        for (String field:List.of("old_qty","new_qty")) {
            validateQuantity(raw,field);
            check(!str(raw,field).startsWith("-"),"E109",field,"数量不能为负");
        }
        if (reversal) check(qty(row,"new_qty").signum()==0,"E109","new_qty","全额冲销的新版量须为零");
    }

    private int seq(JsonNode row) { return Integer.parseInt(str(row,"change_seq")); }
    private BigDecimal qty(JsonNode row,String field) { return new BigDecimal(str(row,field)); }

    private void reconcile(List<ObjectNode> group,JsonNode previous) {
        var revisions=new TreeMap<Integer,ObjectNode>();
        for (var row:group) {
            var first=revisions.putIfAbsent(seq(row),row);
            if (first!=null) {
                if (!key(first,VALUES).equals(key(row,VALUES))) {
                    conflict(group,"change_seq","同一业务键的同序号修订内容冲突");
                    return;
                }
                duplicates++;
            }
        }
        ObjectNode last=null;
        for (var row:revisions.values()) {
            if ("REVERSAL".equals(str(row,"event_type"))) {
                if (last==null || !"REVISION".equals(str(last,"event_type")) ||
                        !str(last,"source_ref").equals(str(row,"reversal_ref"))) {
                    reject(row,"E104","reversal_ref","缺少同键有效原修订，挂起待补");
                    return;
                }
                if (qty(row,"old_qty").compareTo(qty(last,"new_qty"))!=0) {
                    reject(row,"E103","old_qty","冲销量与原修订数量不符");
                    return;
                }
            }
            last=row;
        }
        var current=revisions.lastEntry().getValue();
        if (previous!=null && (seq(current)<seq(previous) || (seq(current)==seq(previous)
                && !key(current,VALUES).equals(key(previous,VALUES))))) {
            reject(current,"E103","change_seq","修订早于已确认版或与其同序号异值，请核对来源");
            return;
        }
        var amount=qty(current,"new_qty");
        set(current,"independent_qty",number(amount),"result_value",number(amount),
            "delta",number(amount.subtract(qty(current,"old_qty"))),
            "events",group.stream().map(r->r.get("raw")).toList());
        for (var row:group) if (row!=current) row.put("absorbed",true);
    }

    @Override protected void finish() {
        duplicates=inputs.size()-rows.size();
        var old=new HashMap<List<String>,JsonNode>();
        for (var r:prior) old.put(key(r,KEY),r);
        for (var group:groups(KEY,r->!has(r,"code"))) {
            reconcile(group,old.get(key(group.getFirst(),KEY)));
            if (group.stream().anyMatch(r->has(r,"code"))) {
                for (var r:group) if (!has(r,"code")) reject(r,"E104","source_line","同键修订须一起重检");
            }
        }
        rows.removeIf(r->has(r,"absorbed"));
        sort(KEY);
        set(report,"derived_count",rows.stream().filter(r->has(r,"derived_rejected")).count());
    }

    @Override protected int duplicates() { return duplicates; }
}

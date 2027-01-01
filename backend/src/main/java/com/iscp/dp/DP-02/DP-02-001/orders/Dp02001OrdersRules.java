package com.iscp.dp.dp02.dp02001.orders;

import com.iscp.dp.workflow.PlanningRules;
import java.math.BigDecimal;
import java.time.DateTimeException;
import java.time.OffsetDateTime;
import java.util.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.ObjectNode;

/** A cumulative snapshot covers all shipment movements through its sequence. */
final class Dp02001OrdersRules extends PlanningRules {
    private static final String KEY="order_no line_no delivery_batch";
    private static final String QUANTITIES="ordered_qty shipped_qty cancelled_qty";
    private int events;

    @Override protected void resolve(ObjectNode row,ObjectNode raw) {
        normalize(row,raw,KEY,"SO01","001","B01");
        set(row,"snapshot",source.upstream().id(),"unit",cfg.get("unit"),"negative",false,"cutoff",cfg.get("cutoff"));
        copy(row,raw,"event_type change_seq shipment_id reversal_ref updated_at received_at source_system");
        required(raw,"source_ref business_date "+KEY+" change_seq event_type source_system","补齐来源、日期、订单、行、交付批次和序号");
        check(str(cfg,"source_system").equals(str(raw,"source_system")),"E101","source_system","来源系统未授权");
        check(date(str(row,"day")),"E109","business_date","业务发生日无效");
        check(str(raw,"change_seq").matches("[1-9][0-9]{0,8}"),"E109","change_seq","变更序号须为正整数，最多九位");
        var cutoff=OffsetDateTime.parse(str(cfg,"cutoff"));
        check(!java.time.LocalDate.parse(str(row,"day")).isAfter(cutoff.atZoneSameInstant(java.time.ZoneId.of("Asia/Shanghai")).toLocalDate()),
            "E105","business_date","发生日晚于截面，须派生重述版");
        if(has(raw,"updated_at") || has(raw,"received_at")) {
            required(raw,"updated_at received_at","请同时提供来源更新和接收时间");
            for(String field:List.of("updated_at","received_at")) {
                try { timestamp(str(raw,field)); }
                catch(DateTimeException ex) { throw new Rejected("E109",field,"请提供带时区的时间"); }
            }
            check(!timestamp(str(raw,"updated_at")).isAfter(timestamp(str(raw,"received_at"))),"E109","received_at","接收不得早于来源更新");
            check(!timestamp(str(raw,"received_at")).isAfter(cutoff),"E105","received_at","晚到记录超出当前截止，须派生重述版");
        } else {
            check(str(raw,"event_type").equals("SNAPSHOT") && str(raw,"change_seq").equals("1"),
                "E102","received_at","变更与发运须提供来源更新和接收时间");
            row.put("time_basis","演示八列截面，来源时刻未提供");
        }
        String type=str(raw,"event_type");
        switch(type) {
            case "SNAPSHOT" -> {
                required(raw,QUANTITIES,"请提供订购、累计发运和取消量");
                check(!has(raw,"shipment_id")&&!has(raw,"reversal_ref"),"E109","event_type","快照不得指定发运行或冲销引用");
            }
            case "SHIPMENT","REVERSAL" -> {
                required(raw,"shipment_id shipped_qty","补齐发运行和本次发运量");
                check(!has(raw,"ordered_qty")&&!has(raw,"cancelled_qty"),"E109","event_type","增量只填写本次发运量");
                if(type.equals("REVERSAL")) required(raw,"reversal_ref","冲销缺少原发运行，挂起待补");
                else check(!has(raw,"reversal_ref"),"E109","reversal_ref","发运不得带冲销引用");
            }
            default -> throw new Rejected("E109","event_type","未知事件类型");
        }
        for(String field:QUANTITIES.split(" ")) if(has(raw,field))
            check(str(raw,field).matches("[0-9]{1,18}([.][0-9]{1,8})?"),"E109",field,"数量须为非负十进制，最多八位小数");
    }

    private int seq(JsonNode row) { return Integer.parseInt(str(row,"change_seq")); }
    private BigDecimal qty(JsonNode r,String k) { return new BigDecimal(str(r.path("raw"),k)); }

    private void balance(List<ObjectNode> group) {
        var snapshots=new TreeMap<Integer,ObjectNode>();
        var movements=new LinkedHashMap<String,ObjectNode>();
        for(var r:group) {
            boolean snapshot=str(r,"event_type").equals("SNAPSHOT");
            var first=snapshot?snapshots.putIfAbsent(seq(r),r):movements.putIfAbsent(str(r,"shipment_id"),r);
            if(first!=null) {
                String fields="business_date change_seq event_type reversal_ref "+QUANTITIES;
                if(!key(first.get("raw"),fields).equals(key(r.get("raw"),fields))) {
                    conflict(List.of(first,r),snapshot?"change_seq":"shipment_id","同一变更序号或发运行存在冲突");
                    return;
                }
            }
        }
        if(snapshots.isEmpty()) {
            for(var r:group) reject(r,"E104","change_seq","缺少订购快照，挂起待补");
            return;
        }
        var current=snapshots.lastEntry().getValue();
        int base=seq(current);
        var reversed=new HashSet<String>();
        BigDecimal shipped=qty(current,"shipped_qty");
        for(var r:movements.values()) {
            var amount=qty(r,"shipped_qty");
            if(str(r,"event_type").equals("REVERSAL")) {
                String ref=str(r,"reversal_ref");
                var original=movements.get(ref);
                if(original==null || !str(original,"event_type").equals("SHIPMENT") || seq(original)>=seq(r)) {
                    reject(r,"E104","reversal_ref","缺少更早的原始发运行，挂起待补");
                    return;
                }
                if(!reversed.add(ref) || amount.compareTo(qty(original,"shipped_qty"))!=0) {
                    reject(r,"E103","reversal_ref","重复冲销或与原发运数量不符");
                    return;
                }
                amount=amount.negate();
            }
            if(seq(r)>base) shipped=shipped.add(amount);
        }
        var ordered=qty(current,"ordered_qty");
        var cancelled=qty(current,"cancelled_qty");
        var open=ordered.subtract(shipped).subtract(cancelled);
        var trace=group.stream().map(r->r.get("raw")).toList();
        set(current,"events",trace,"ordered_qty",number(ordered),"shipped_qty",number(shipped),
            "actual_qty",number(shipped),"cancelled_qty",number(cancelled),"open_qty",number(open),
            "negative",open.signum()<0,"result_value",number(open));
        if(open.signum()<0 || shipped.signum()<0) {
            current.put("rule","R04");
            reject(current,"E109","shipped_qty",open.signum()<0?"发运与取消合计超订购，隔离待核对":"冲销后发运量为负，隔离待核对");
        }
        for(var r:group) if(r!=current) r.put("absorbed",true);
    }

    @Override protected void finish() {
        events=rows.size();
        refs("同版来源引用存在不同内容");
        for(var group:groups(KEY,r->true)) {
            if(group.stream().noneMatch(r->has(r,"code"))) balance(group);
            if(group.stream().anyMatch(r->has(r,"code"))) {
                for(var r:group) if(!has(r,"code")&&!has(r,"absorbed"))
                    reject(r,"E104","order_no","同一业务键存在异常，待整组重检");
            }
        }
        rows.removeIf(r->has(r,"absorbed"));
        sort(KEY);
        set(report,"event_count",events,"negative_count",rows.stream().filter(r->has(r,"negative")).count());
    }

    @Override protected int duplicates() { return inputs.size()-events; }
}

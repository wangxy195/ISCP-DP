package com.iscp.dp.dp02.dp02009.ledger;

import com.iscp.dp.workflow.RevisionRules;
import java.math.*;
import java.time.*;
import java.util.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.ObjectNode;

public final class Dp02009LedgerRules extends RevisionRules {
    private static final String SERIES="channel_code sku_code feed_code";
    private static final String DAY=SERIES+" signal_day";
    private static final String KEY=DAY+" source_line";
    private static final String LOCKED="day shipped_qty sold_qty ordered_qty inventory_qty inventory_at";
    private static final List<String> FLOWS=List.of("shipped_qty","sold_qty","activated_qty","ordered_qty");
    private final Map<List<String>,JsonNode> confirmed=new HashMap<>();

    Dp02009LedgerRules() { super(KEY,LOCKED+" activated_qty event_type reversal_ref"); }

    static boolean validDay(String day) { return day.length()==10 && date(day); }

    @Override protected void prepare() {
        for (var r:prior) confirmed.put(key(r,KEY),r);
    }

    @Override protected void resolve(ObjectNode row,ObjectNode raw) {
        normalize(row,raw,DAY,"DIRECT","K01","ERP","2027-04-01");
        copy(row,raw,"change_seq event_type reversal_ref updated_at received_at source_line");
        if (!has(raw,"source_line")) row.set("source_line",raw.get("source_ref"));
        set(row,"snapshot",source.snapshot(),"upstream",cfg.get("upstream"),"unit",cfg.get("unit"),
            "cutoff",cfg.get("cutoff"),"signal_basis","发运");
        required(raw,"source_ref business_date "+DAY+" change_seq event_type","请补齐来源引用、业务日、渠道、SKU、来源和日期");
        boolean reversal=validateRevision(row,raw);
        String day=str(row,"signal_day");
        check(validDay(day) && day.compareTo(str(row,"day"))<=0,"E109","signal_day","信号日期须有效且不晚于业务日");
        if (!reversal) check(!str(raw,"shipped_qty").isEmpty(),"E102","shipped_qty","缺少发运量，不能按零处理");
        for (String field:List.of("shipped_qty","sold_qty","activated_qty","ordered_qty","inventory_qty")) {
            if (str(raw,field).isEmpty()) continue;
            validateQuantity(raw,field);
            var value=new BigDecimal(str(raw,field));
            check(value.signum()>=0,"E109",field,"数量不得为负");
            row.put(field,number(value));
        }
        check(has(row,"inventory_qty")==has(raw,"inventory_at"),"E102","inventory_at","库存量和库存时点须同时提供");
        if (has(raw,"inventory_at")) {
            try {
                var at=timestamp(str(raw,"inventory_at"));
                check(at.atZoneSameInstant(ZoneId.of("Asia/Shanghai")).toLocalDate().toString().equals(day),
                    "E109","inventory_at","库存时点须属于信号日");
                check(!at.isAfter(timestamp(str(cfg,"cutoff"))) &&
                    (!has(row,"updated_at") || !at.isAfter(timestamp(str(row,"updated_at")))),
                    "E105","inventory_at","库存时点晚于截面或来源更新");
                row.put("inventory_at",at.toInstant().toString());
            } catch (DateTimeException e) { throw new Rejected("E109","inventory_at","库存时点须带时区"); }
        }
    }

    @Override protected void effectiveRevision(ObjectNode row) {
        if ("REVERSAL".equals(str(row,"event_type"))) {
            set(row,"decision","已冲销","result_value","已冲销","missing",false);
            return;
        }
        var old=confirmed.get(key(row,KEY));
        if (old!=null && !"REVERSAL".equals(str(old,"event_type")) &&
                !str(old,"activated_qty").equals(str(row,"activated_qty"))) {
            if (!key(row,LOCKED).equals(key(old,LOCKED))) {
                reject(row,"E103","activated_qty","激活重述不得改写已锁发运或其他信号");
                return;
            }
            set(row,"rule","R04","decision","仅重述激活");
        } else row.put("decision","采用最新修订");
        row.put("result_value",str(row,"shipped_qty"));
    }

    @Override protected void finish() {
        super.finish();
        for (var group:groups(DAY,r->!has(r,"code") && !"REVERSAL".equals(str(r,"event_type")))) {
            var missing=new ArrayList<String>();
            if (group.stream().noneMatch(r->has(r,"sold_qty"))) missing.add("售出");
            if (group.stream().noneMatch(r->has(r,"activated_qty"))) missing.add("激活");
            for (var r:group) {
                r.put("missing",!missing.isEmpty());
                if (!missing.isEmpty()) r.put("reason","缺报 "+String.join("、",missing));
            }
        }
        for (var group:groups(SERIES+" inventory_at",r->!has(r,"code") && has(r,"inventory_at")
                && !"REVERSAL".equals(str(r,"event_type")))) {
            if (group.stream().map(r->str(r,"inventory_qty")).distinct().count()>1)
                conflict(group,"inventory_qty","同一库存时点存在不同数量");
        }
    }

    /** Aggregate the entire authorized selection before pagination. Stocks never accumulate over time. */
    public static void summarize(List<ObjectNode> rows,ObjectNode result,boolean valid) {
        result.putNull("missing_rate");
        if (!valid) return;
        var days=new HashSet<List<String>>();
        var missing=new HashSet<List<String>>();
        var latest=new LinkedHashMap<List<String>,ObjectNode>();
        var totals=new LinkedHashMap<String,BigDecimal>();
        for (var r:rows) {
            if ("REVERSAL".equals(str(r,"event_type"))) continue;
            days.add(key(r,DAY));
            if (has(r,"missing")) missing.add(key(r,DAY));
            for (String field:FLOWS) if (has(r,field)) totals.merge(field,new BigDecimal(str(r,field)),BigDecimal::add);
            if (has(r,"inventory_at")) latest.merge(key(r,SERIES),r,(a,b)->
                Instant.parse(str(a,"inventory_at")).isBefore(Instant.parse(str(b,"inventory_at")))?b:a);
        }
        result.put("expected_count",days.size()).put("missing_count",missing.size());
        if (!days.isEmpty()) result.put("missing_rate",BigDecimal.valueOf(100L*missing.size())
            .divide(BigDecimal.valueOf(days.size()),2,RoundingMode.HALF_EVEN));
        var flows=result.putObject("flows");
        totals.forEach((field,value)->flows.put(field,number(value)));
        var stocks=result.putArray("closing_inventory");
        for (var r:latest.values()) {
            var stock=stocks.addObject();
            copy(stock,r,SERIES+" inventory_at inventory_qty source_ref");
        }
    }
}

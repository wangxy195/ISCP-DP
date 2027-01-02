package com.iscp.dp.dp03.dp03002.largebid;

import com.iscp.dp.workflow.RevisionRules;
import java.math.*;
import java.util.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.ObjectNode;

final class Dp03002LargebidRules extends RevisionRules {
    private static final String KEY="bid_id project_id conversion_line";
    private final Map<List<String>,JsonNode> projects=new HashMap<>();
    private final Map<List<String>,List<JsonNode>> chains=new HashMap<>();
    private final Map<String,BigDecimal> allocated=new HashMap<>();

    Dp03002LargebidRules() {
        super(KEY,"day forecast_qty converted_qty cancel_qty event_type reversal_ref");
    }

    @Override protected void prepare() {
        for (var project:cfg.path("projects")) projects.put(key(project,KEY),project);
        // Include all visible assignments, even when previewing just one bid.
        for (var event:cfg.path("conversions")) {
            chains.computeIfAbsent(key(event,KEY),k->new ArrayList<>()).add(event);
            if ("ACTIVE".equals(str(event,"state")))
                allocated.merge(str(event,"order_ref"),event.get("share_qty").decimalValue(),BigDecimal::add);
        }
    }

    @Override protected void resolve(ObjectNode row,ObjectNode raw) {
        normalize(row,raw,KEY,"B01","P01","L01");
        copy(row,raw,"change_seq event_type reversal_ref updated_at received_at");
        set(row,"snapshot",source.snapshot(),"upstream",cfg.get("upstream"),"unit",cfg.get("unit"),"cutoff",cfg.get("cutoff"));
        required(raw,"source_ref business_date "+KEY+" change_seq event_type","请填写来源引用、业务日、标段、项目与转单行");
        if (validateRevision(row,raw)) return;
        for (String field:List.of("forecast_qty","converted_qty","cancel_qty")) {
            check(!str(raw,field).isEmpty(),"E102",field,"请填写项目预测、已转订单和取消项目量");
            validateQuantity(raw,field);
            var value=new BigDecimal(str(raw,field));
            check(value.signum()>=0,"E109",field,"数量不得为负");
            row.put(field,number(value));
        }
    }

    @Override protected void finish() {
        for (var group:groups("source_ref",r->!has(r,"code"))) {
            if (group.size()>1 && group.stream().map(r->key(r,KEY)).distinct().count()>1)
                conflict(group,"source_ref","同一来源引用对应不同标段、项目或转单行");
        }
        super.finish();
    }

    @Override protected void effectiveRevision(ObjectNode row) {
        if ("REVERSAL".equals(str(row,"event_type"))) {
            set(row,"decision","已冲销","result_value","0","overlap_orders",List.of());
            return;
        }
        var key=key(row,KEY);
        var project=projects.get(key);
        if (project==null) {
            reject(row,"E104","bid_id","截面内没有对应的标段、项目和转单行");
            return;
        }
        copy(row,project,"opportunity_id delivery_batch");
        var events=chains.getOrDefault(key,List.of());
        var overlaps=new LinkedHashSet<String>();
        var active=BigDecimal.ZERO;
        var withheld=BigDecimal.ZERO;
        boolean pending=false;
        for (var event:events) {
            var qty=event.get("share_qty").decimalValue();
            String order=str(event,"order_ref");
            switch (str(event,"state")) {
                case "ACTIVE" -> {
                    // A consumption reference identifies the same conversion, never a second debit.
                    active=active.add(qty);
                    if (allocated.get(order).compareTo(event.get("order_qty").decimalValue())>0) overlaps.add(order);
                }
                case "PENDING" -> pending=true;
                case "WITHHOLD","RESTORE" -> {
                    if (!has(event,"owner_ref")) pending=true;
                    if ("WITHHOLD".equals(str(event,"state"))) withheld=withheld.add(qty);
                }
                default -> pending=true;
            }
        }
        set(row,"conversions",events,"withheld_qty",number(withheld));
        if (!overlaps.isEmpty()) {
            set(row,"rule","R04","overlap_orders",overlaps,"decision","挂起");
            reject(row,"E103","converted_qty","订单 "+String.join("、",overlaps)+" 分配份额超过订单量，挂起待核对");
            return;
        }
        if (pending) {
            reject(row,"E104","converted_qty","撤单待项目负责人确认是否恢复候选");
            return;
        }
        var forecast=project.get("forecast_qty").decimalValue();
        var cancelled=project.get("cancel_qty").decimalValue();
        var rate=project.get("win_rate").decimalValue();
        if (rate.signum()<0 || rate.compareTo(BigDecimal.ONE)>0) {
            reject(row,"E109","win_rate","赢率须在 0 到 1 之间");
            return;
        }
        for (String field:List.of("forecast_qty","converted_qty","cancel_qty")) {
            var expected=field.equals("converted_qty")?active:project.get(field).decimalValue();
            if (!number(expected).equals(str(row,field))) {
                reject(row,"E103",field,"与来源转单链不一致，应为 "+number(expected));
                return;
            }
        }
        var balance=forecast.subtract(active).subtract(cancelled).subtract(withheld);
        if (balance.signum()<0) {
            reject(row,"E103","forecast_qty","已转、取消和不恢复量合计超过项目预测");
            return;
        }
        set(row,"overlap_orders",overlaps,"win_rate",number(rate),"balance_qty",number(balance),
            "decision","已核实","result_value",number(balance.multiply(rate).setScale(8,RoundingMode.HALF_EVEN)));
    }
}

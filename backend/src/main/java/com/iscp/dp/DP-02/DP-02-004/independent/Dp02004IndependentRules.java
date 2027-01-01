package com.iscp.dp.dp02.dp02004.independent;

import com.iscp.dp.workflow.RevisionRules;
import java.math.BigDecimal;
import java.util.List;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.ObjectNode;

/** One effective revision per source line, product, customer and week. */
final class Dp02004IndependentRules extends RevisionRules {
    private static final String KEY="source_line product_code customer_code demand_week";
    private static final String VALUES="day old_qty new_qty derived parent_ref event_type reversal_ref";
    Dp02004IndependentRules() { super(KEY,VALUES); }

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
        boolean reversal=validateRevision(row,raw);
        required(raw,"old_qty new_qty","请提供原版量和新版量");
        for (String field:List.of("old_qty","new_qty")) {
            validateQuantity(raw,field);
            check(!str(raw,field).startsWith("-"),"E109",field,"数量不能为负");
        }
        if (reversal) check(qty(row,"new_qty").signum()==0,"E109","new_qty","全额冲销的新版量须为零");
    }

    private BigDecimal qty(JsonNode row,String field) { return new BigDecimal(str(row,field)); }

    @Override protected boolean reversalMatches(ObjectNode row,ObjectNode last) {
        return qty(row,"old_qty").compareTo(qty(last,"new_qty"))==0;
    }

    @Override protected void effectiveRevision(ObjectNode current) {
        var amount=qty(current,"new_qty");
        set(current,"independent_qty",number(amount),"result_value",number(amount),
            "delta",number(amount.subtract(qty(current,"old_qty"))));
    }

    @Override protected void finish() {
        super.finish();
        set(report,"derived_count",rows.stream().filter(r->has(r,"derived_rejected")).count());
    }
}

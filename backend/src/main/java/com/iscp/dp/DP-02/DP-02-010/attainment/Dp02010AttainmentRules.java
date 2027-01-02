package com.iscp.dp.dp02.dp02010.attainment;

import com.iscp.dp.workflow.RevisionRules;
import java.math.*;
import java.time.*;
import java.util.*;
import tools.jackson.databind.node.ObjectNode;

final class Dp02010AttainmentRules extends RevisionRules {
    private static final String DIMENSIONS="customer_code sku_code target_period lead_time";
    private static final String COHORT="customer_code sku_code lead_time";

    Dp02010AttainmentRules() {
        super(DIMENSIONS+" source_line","day due_qty shipped_qty next_qty event_type reversal_ref");
    }

    static boolean validPeriod(String value) {
        return value.matches("[0-9]{4}-(0[1-9]|1[0-2])");
    }

    @Override protected void resolve(ObjectNode row,ObjectNode raw) {
        normalize(row,raw,DIMENSIONS,"C01","K01","2027-03","L1");
        copy(row,raw,"change_seq event_type reversal_ref updated_at received_at source_line");
        if (!has(raw,"source_line")) row.set("source_line",raw.get("source_ref"));
        set(row,"snapshot",source.snapshot(),"upstream",cfg.get("upstream"),"unit",cfg.get("unit"),
            "cutoff",cfg.get("cutoff"),"sample",false);
        required(raw,"source_ref business_date "+DIMENSIONS+" change_seq event_type","请补齐来源引用、业务日、客户、SKU、目标期和提前期");
        boolean reversal=validateRevision(row,raw);
        var period=cfg.path("periods").path(str(row,"target_period"));
        check(period.isObject(),"E104","target_period","截面中无目标期关账日历");
        copy(row,period,"due_date closed_at");
        for (String field:List.of("due_qty","shipped_qty","next_qty")) {
            if (str(raw,field).isEmpty()) {
                check(reversal || field.equals("shipped_qty"),"E102",field,"请填写到期原报与下期原报");
                continue;
            }
            validateQuantity(raw,field);
            var value=new BigDecimal(str(raw,field));
            check(value.signum()>=0,"E109",field,"数量不得为负");
            row.put(field,number(value));
        }
    }

    private void exclude(ObjectNode row,String decision,String reason) {
        set(row,"decision",decision,"reason",reason,"result_value",decision,"attainment",null);
    }

    @Override protected void effectiveRevision(ObjectNode row) {
        var cutoff=timestamp(str(cfg,"cutoff"));
        if ("REVERSAL".equals(str(row,"event_type"))) {
            exclude(row,"已冲销","冲销行不参加校准");
        } else if (LocalDate.parse(str(row,"due_date")).isAfter(cutoff.atZoneSameInstant(ZoneId.of("Asia/Shanghai")).toLocalDate())) {
            exclude(row,"未到期","目标期尚未到期");
        } else if (!has(row,"closed_at") || timestamp(str(row,"closed_at")).isAfter(cutoff)) {
            exclude(row,"未关账","截止时点未关账");
        } else if ("0".equals(str(row,"due_qty"))) {
            row.put("rule","R04");
            exclude(row,"未定义","到期原报为零，不自动校准");
        } else if (!has(row,"shipped_qty")) {
            reject(row,"E102","shipped_qty","缺少关账出货，不能按零处理");
        } else row.put("sample",true);
    }

    @Override protected void finish() {
        super.finish();
        // Divide sums only after revision resolution. Never multiply by a rounded display rate.
        for (var group:groups(COHORT,r->!has(r,"code") && has(r,"sample"))) {
            BigDecimal due=BigDecimal.ZERO,shipped=BigDecimal.ZERO;
            for (var r:group) {
                due=due.add(new BigDecimal(str(r,"due_qty")));
                shipped=shipped.add(new BigDecimal(str(r,"shipped_qty")));
            }
            var percent=shipped.movePointRight(2).divide(due,2,RoundingMode.HALF_EVEN);
            for (var r:group) {
                var suggestion=new BigDecimal(str(r,"next_qty")).multiply(shipped).divide(due,8,RoundingMode.HALF_EVEN);
                set(r,"decision","有效样本","due_total",number(due),"shipped_total",number(shipped),
                    "sample_count",group.size(),"attainment",percent.toPlainString()+"%","result_value",number(suggestion));
            }
        }
    }
}

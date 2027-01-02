package com.iscp.dp.dp02.dp02008.cleaning;

import com.iscp.dp.workflow.RevisionRules;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.ObjectNode;

/** The supplied median is a cross-check. Only closed observations can supply training values. */
final class Dp02008CleaningRules extends RevisionRules {
    private static final String SERIES="sku_code site_code";
    private static final String KEY=SERIES+" history_day";
    private final Map<List<String>,JsonNode> actuals=new HashMap<>();
    private final Map<List<String>,List<JsonNode>> series=new HashMap<>();

    Dp02008CleaningRules() { super(KEY,"day raw_qty stockout_flag median_qty event_type reversal_ref"); }

    @Override protected void prepare() {
        for (var day:cfg.path("observations")) {
            actuals.put(key(day,KEY),day);
            series.computeIfAbsent(key(day,SERIES),k->new ArrayList<>()).add(day);
        }
    }

    @Override protected void resolve(ObjectNode row,ObjectNode raw) {
        normalize(row,raw,KEY,"K01","DC01","2027-04-01");
        copy(row,raw,"stockout_flag change_seq event_type reversal_ref updated_at received_at");
        set(row,"snapshot",source.snapshot(),"upstream",cfg.get("upstream"),"unit",cfg.get("unit"),"cutoff",cfg.get("cutoff"));
        required(raw,"source_ref business_date "+KEY+" stockout_flag change_seq event_type","请补齐来源、业务日、SKU、地点、历史日、原始量和缺货标志");
        check(!str(raw,"raw_qty").isEmpty(),"E102","raw_qty","请填写原始关账量");
        validateRevision(row,raw);
        String day=str(row,"history_day");
        check(date(day) && day.length()==10 && day.compareTo(str(row,"day"))<=0,"E109","history_day","历史日须有效且不晚于业务日");
        check(Set.of("是","否").contains(str(row,"stockout_flag")),"E109","stockout_flag","缺货标志须为是或否");
        for (String field:List.of("raw_qty","median_qty")) {
            if (str(raw,field).isEmpty()) continue;
            validateQuantity(raw,field);
            var value=new BigDecimal(str(raw,field));
            check(value.signum()>=0,"E109",field,"数量不得为负");
            row.put(field,number(value));
        }
    }

    private String exclusion(JsonNode day,JsonNode target) {
        if (str(day,"history_day").compareTo(str(target,"history_day"))>=0) return "非历史样本";
        if (has(day,"evidence_ref")) return "缺货日";
        if (has(day,"abnormal")) return "异常日";
        if (!str(day,"channel").equals(str(target,"channel"))) return "渠道不同";
        if (!str(day,"phase_code").equals(str(target,"phase_code"))) return "阶段不同";
        if (LocalDate.parse(str(day,"history_day")).getDayOfWeek()!=LocalDate.parse(str(target,"history_day")).getDayOfWeek())
            return "星期不同";
        return "";
    }

    @Override protected void effectiveRevision(ObjectNode row) {
        if ("REVERSAL".equals(str(row,"event_type"))) {
            set(row,"decision","已冲销","repaired",false,"result_value","已冲销");
            return;
        }
        var target=actuals.get(key(row,KEY));
        if (target==null) {
            reject(row,"E104","history_day","截面内无对应关账实绩");
            return;
        }
        copy(row,target,"actual_ref evidence_ref channel phase_code");
        if (target.path("raw_qty").decimalValue().compareTo(new BigDecimal(str(row,"raw_qty")))!=0) {
            reject(row,"E103","raw_qty","原始量与关账实绩不一致");
            return;
        }
        if (!has(target,"evidence_ref")) {
            if (has(target,"abnormal")) {
                reject(row,"E104","history_day","异常日缺少缺货证据，待复核");
                return;
            }
            set(row,"rule","R04","repaired",false,"decision","保留原值","result_value",str(row,"raw_qty"),
                "reason","无缺货证据，保留关账实绩");
            return;
        }
        if (!"是".equals(str(row,"stockout_flag"))) {
            reject(row,"E103","stockout_flag","缺货标志与截面证据冲突");
            return;
        }
        var values=new ArrayList<BigDecimal>();
        var refs=row.putArray("sample_refs");
        var excluded=row.putArray("excluded");
        for (var day:series.get(key(row,SERIES))) {
            if (day==target) continue;
            String reason=exclusion(day,target);
            if (!reason.isEmpty()) {
                excluded.add(obj("ref",day.get("actual_ref"),"reason",reason));
                continue;
            }
            values.add(day.path("raw_qty").decimalValue());
            refs.add(day.get("actual_ref"));
        }
        if (values.isEmpty()) {
            reject(row,"E104","median_qty","无可比非缺货日，不能修补");
            return;
        }
        values.sort(BigDecimal::compareTo);
        int n=values.size();
        var median=values.get((n-1)/2).add(values.get(n/2)).divide(BigDecimal.valueOf(2));
        row.put("computed_median",number(median));
        if (has(row,"median_qty") && median.compareTo(new BigDecimal(str(row,"median_qty")))!=0) {
            reject(row,"E103","median_qty","送入中位数与截面复算结果不一致");
            return;
        }
        set(row,"repaired",true,"decision","采用修补","clean_value",number(median),"result_value",number(median));
    }
}

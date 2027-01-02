package com.iscp.dp.dp03.dp03001.opportunity;

import com.iscp.dp.workflow.RevisionRules;
import java.math.*;
import java.time.LocalDate;
import java.time.temporal.IsoFields;
import java.util.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.ObjectNode;

final class Dp03001OpportunityRules extends RevisionRules {
    private static final String PROJECT="opportunity_id product_code";
    private static final String KEY=PROJECT+" delivery_week";
    private final Map<List<String>,JsonNode> projects=new HashMap<>();

    Dp03001OpportunityRules() {
        super(KEY,"day remaining_qty win_rate week_count event_type reversal_ref");
    }

    @Override protected void prepare() {
        for (var project:cfg.path("projects")) projects.put(key(project,PROJECT),project);
    }

    @Override protected void resolve(ObjectNode row,ObjectNode raw) {
        normalize(row,raw,KEY,"O01","K01","2027-W14");
        copy(row,raw,"change_seq event_type reversal_ref updated_at received_at");
        set(row,"snapshot",source.snapshot(),"upstream",cfg.get("upstream"),"unit",cfg.get("unit"),"cutoff",cfg.get("cutoff"));
        required(raw,"source_ref business_date "+KEY+" change_seq event_type","请填写来源引用、业务日、商机、产品与交付周");
        if (validateRevision(row,raw)) return;
        for (String field:List.of("remaining_qty","win_rate","week_count")) {
            check(!str(raw,field).isEmpty(),"E102",field,"请填写商机余量、赢率和交付周数");
            validateQuantity(raw,field);
            var value=new BigDecimal(str(raw,field));
            check(value.signum()>=0,"E109",field,"数量不得为负");
            if (field.equals("win_rate")) check(value.compareTo(BigDecimal.ONE)<=0,"E109",field,"赢率须在 0 到 1 之间");
            if (field.equals("week_count")) check(value.signum()>0 && value.stripTrailingZeros().scale()<=0 &&
                value.compareTo(BigDecimal.valueOf(52))<=0,"E109",field,"交付周数须为 1 至 52 的整数");
            row.put(field,number(value));
        }
    }

    private static String week(LocalDate date) {
        return String.format(Locale.ROOT,"%04d-W%02d",date.get(IsoFields.WEEK_BASED_YEAR),date.get(IsoFields.WEEK_OF_WEEK_BASED_YEAR));
    }

    @Override protected void finish() {
        for (var group:groups("source_ref",r->!has(r,"code"))) {
            if (group.size()>1 && group.stream().map(r->key(r,KEY)).distinct().count()>1)
                conflict(group,"source_ref","同一来源引用对应不同商机、产品或首交付周");
        }
        super.finish();
    }

    private void exclude(ObjectNode row,String decision) {
        set(row,"weighted_qty","0","unphased_qty","0","unphased",false,"result_value","0");
        row.put("decision",decision);
        row.putArray("schedule");
    }

    @Override protected void effectiveRevision(ObjectNode row) {
        if ("REVERSAL".equals(str(row,"event_type"))) {
            exclude(row,"已冲销");
            return;
        }
        var project=projects.get(key(row,PROJECT));
        if (project==null) {
            reject(row,"E104","opportunity_id","截面内无可见的商机与产品");
            return;
        }
        copy(row,project,"project_ref stage_code order_ref large_order_ref close_date offset_days");
        var total=project.get("total_qty").decimalValue();
        var converted=project.get("converted_qty").decimalValue();
        var balance=total.subtract(converted);
        var rate=project.get("win_rate").decimalValue();
        int weeks=project.get("week_count").asInt();
        var start=LocalDate.parse(str(project,"close_date")).plusDays(project.get("offset_days").asInt());
        set(row,"total_qty",number(total),"converted_qty",number(converted),"delivery_date",start.toString());
        if (!week(start).equals(str(row,"delivery_week"))) {
            reject(row,"E103","delivery_week","首交付周应为 "+week(start));
            return;
        }
        for (var field:List.of("remaining_qty","win_rate","week_count")) {
            String expected=switch(field) {
                case "remaining_qty" -> number(balance);
                case "win_rate" -> number(rate);
                default -> Integer.toString(weeks);
            };
            if (!expected.equals(str(row,field))) {
                reject(row,"E103",field,"与 CRM 截面不一致，应为 "+expected);
                return;
            }
        }
        if (has(project,"large_order_ref")) {
            exclude(row,"大单排除");
            set(row,"rule","R04","reason","已纳入指定大单 "+str(project,"large_order_ref"));
            return;
        }
        if (balance.signum()==0) {
            exclude(row,"无未转余额");
            return;
        }
        var shares=project.path("approved_shares");
        if (!shares.isArray() || (!shares.isEmpty() && shares.size()!=weeks)) {
            reject(row,"E104","week_count","缺少完整的分期依据");
            return;
        }
        var schedule=row.putArray("schedule");
        var weighted=balance.multiply(rate).setScale(8,RoundingMode.HALF_EVEN);
        BigDecimal cumulative=BigDecimal.ZERO,allocated=BigDecimal.ZERO;
        // Round cumulative targets so that even fractional splits conserve the approved total.
        for (int i=0;i<weeks;i++) {
            var share=shares.isEmpty()?null:shares.get(i);
            if (share!=null && share.isNumber()) cumulative=cumulative.add(share.decimalValue());
            if (share!=null && (!share.isNumber() || share.decimalValue().signum()<0 || cumulative.compareTo(BigDecimal.ONE)>0)) {
                schedule.removeAll();
                reject(row,"E103","week_count","批准比例不能为负或合计超过 100%");
                return;
            }
            var target=shares.isEmpty()?weighted.multiply(BigDecimal.valueOf(i+1)).divide(BigDecimal.valueOf(weeks),8,RoundingMode.HALF_EVEN)
                :weighted.multiply(cumulative).setScale(8,RoundingMode.HALF_EVEN);
            var date=start.plusWeeks(i);
            schedule.add(obj("week",week(date),"date",date.toString(),"share",share==null?"1/"+weeks:number(share.decimalValue()),
                "qty",number(target.subtract(allocated))));
            allocated=target;
        }
        var pending=weighted.subtract(allocated);
        set(row,"weighted_qty",number(weighted),"result_value",schedule.get(0).get("qty"),
            "unphased_qty",number(pending),"unphased",pending.signum()>0,"decision",shares.isEmpty()?"等分":"按批准比例");
        if (pending.signum()>0) row.put("reason","已批准比例不足 100%，余额待分期");
    }
}

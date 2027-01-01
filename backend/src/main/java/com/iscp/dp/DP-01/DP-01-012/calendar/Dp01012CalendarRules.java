package com.iscp.dp.dp01.dp01012.calendar;

import com.iscp.dp.workflow.PlanningRules;
import java.util.*;
import java.time.*;
import java.math.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.*;

final class Dp01012CalendarRules extends PlanningRules {
    protected void resolve(ObjectNode r,ObjectNode raw) {
        normalize(r,raw,"bu mfg_week fiscal_month","MBG","2027-W13","2027-03");
        set(r,"location",raw.get("location"),"snapshot",source.upstream().id());
        requiredAll(raw,"补齐来源、业务键和工作日参数");
        String location=str(r,"location"),week=str(r,"mfg_week");
        var loc=cfg.path("locations").path(location);
        check(str(r,"bu").equals(str(cfg,"bu")) && loc.isObject() && contains(source.upstream().config().path("warehouses"),location),
            "E101","location","BU 或地点未获授权");
        LocalDate start;
        try {
            start=LocalDate.parse(week+"-1",java.time.format.DateTimeFormatter.ISO_WEEK_DATE);
            var first=LocalDate.parse(str(cfg,"first_week"));
            if (!week.matches("[0-9]{4}-W[0-9]{2}") || start.isBefore(first) || !start.isBefore(first.plusWeeks(cfg.get("weeks").asInt())))
                throw new DateTimeException("week");
        } catch(DateTimeException e) { throw new Rejected("E109","mfg_week","制造周不在日历范围内"); }
        check(between(str(r,"day"),start.toString(),start.plusDays(7).toString()) && date(str(r,"day")),"E109","business_date","业务日须属于原制造周");
        String quantity=str(raw,"week_qty");
        check(quantity.matches("[0-9]{1,18}([.][0-9]{1,8})?"),"E109","week_qty","周量须为非负数，最多八位小数");
        set(r,"zone",loc.get("zone"),"week_qty",quantity);
        var days=r.putArray("days");
        var missing=r.putArray("unassigned");
        var slices=r.putArray("fiscal_slice");
        var periods=new LinkedHashMap<String,JsonNode>();
        var counts=new LinkedHashMap<String,Integer>();
        for(int i=0;i<7;i++) {
            var d=start.plusDays(i);
            String day=d.toString();
            var hits=active(cfg.path("periods"),day);
            if(hits.size()!=1) { missing.add(day); continue; }
            var p=hits.getFirst();
            String month=str(p,"month");
            boolean work=workday(loc,d);
            periods.put(month,p);
            counts.merge(month,work?1:0,Integer::sum);
            days.add(obj("date",day,"work",work,"mfg_week",week,"month",month,"quarter",p.get("quarter")));
        }
        check(missing.isEmpty(),"E104","fiscal_month","财月区间缺失或重叠，日期无法唯一归属");
        check(periods.size()<=2 && periods.firstEntry().getKey().equals(str(r,"fiscal_month")),"E104","fiscal_month","首财月与制造周不符或跨越超过两个财月");
        check(periods.values().stream().allMatch(p->has(p,"open")),"E105","fiscal_month","涉及已关闭财月，禁止生成新映射");
        int total=counts.values().stream().mapToInt(Integer::intValue).sum();
        if(total==0) {
            set(r,"rule","R04","manual",true);
            reject(r,"E109","days_a","全周无工作日，转人工处理，禁止摊入休息日");
            return;
        }
        var values=new ArrayList<>(counts.values());
        values.add(0);
        int i=0;
        for(String field:List.of("days_a","days_b")) {
            String expected=values.get(i++).toString();
            check(expected.equals(str(raw,field)),"E109",field,"输入与地点工作日历不符，应为 "+expected);
        }
        BigDecimal qty=new BigDecimal(quantity),remaining=qty;
        var result=new StringJoiner("及");
        for(String month:periods.keySet()) {
            int n=counts.get(month);
            var amount=slices.size()+1==counts.size()?remaining:qty.multiply(BigDecimal.valueOf(n)).divide(BigDecimal.valueOf(total),8,RoundingMode.HALF_UP);
            remaining=remaining.subtract(amount);
            slices.add(obj("month",month,"quarter",periods.get(month).get("quarter"),"workdays",n,"quantity",number(amount)));
            result.add(number(amount));
        }
        r.put("result_value",result.toString());
    }
    protected void finish() {
        String msg="同版制造周映射冲突，保留来源待核对";
        conflicts("bu location mfg_week",r->!has(r,"code"),"mfg_week",msg);
        refs(msg);
        sort("mfg_week location");
    }
}

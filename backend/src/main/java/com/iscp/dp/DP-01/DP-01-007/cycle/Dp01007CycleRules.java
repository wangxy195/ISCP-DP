package com.iscp.dp.dp01.dp01007.cycle;

import com.iscp.dp.workflow.PlanningRules;
import java.util.*;
import java.time.*;
import java.math.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.*;

final class Dp01007CycleRules extends PlanningRules {
    private ZonedDateTime instant(String value,LocalDate day,ZoneId zone) {
        if(value.matches("[0-9]{1,2}日")) day=day.withDayOfMonth(Integer.parseInt(value.substring(0,value.length()-1)));
        else if(date(value)) day=LocalDate.parse(value);
        else return timestamp(value).atZoneSameInstant(zone);
        return day.atTime(18,0).atZone(zone);
    }
    protected void resolve(ObjectNode r,ObjectNode raw) {
        normalize(r,raw,"bu cycle_id stage","MBG","2027-04","销售申报");
        r.put("snapshot",source.upstream().id());
        requiredAll(raw,"请补齐来源、业务键与三个日期");
        var cal=source.upstream().config();
        check(str(r,"bu").equals(str(cal,"bu")),"E101","bu","BU 不在授权范围");
        String field="business_date";
        try {
            LocalDate day=LocalDate.parse(str(r,"day"));
            var segments=active(cfg.path("segments"),day.toString());
            check(segments.size()==1,"E104",field,"截止策略区间缺失或重叠");
            var loc=cal.path("locations").path(str(cfg,"location"));
            check(loc.isObject(),"E104","bu","未取得绑定地点的工作日历");
            ZoneId zone;
            try { zone=ZoneId.of(str(loc,"zone")); }
            catch(DateTimeException e) { throw new Rejected("E104","bu","地点时区无效"); }
            set(r,"zone",loc.get("zone"),"segment",segments.getFirst().get("id"),"shifted_days",0);
            var values=new LinkedHashMap<String,ZonedDateTime>();
            for(String k:List.of("cutoff","lock","review")) {
                field=k;
                values.put(k,instant(str(raw,k),day,zone));
            }
            var cutoff=values.get("cutoff");
            int shift=0;
            while(!workday(loc,cutoff.toLocalDate())) {
                set(r,"rule","R04","shifted_days",++shift);
                cutoff=cutoff.plusDays(1);
            }
            values.put("cutoff",cutoff);
            for(String k:List.of("business_date","cutoff","lock","review")) {
                field=k;
                var periods=active(cal.path("periods"),(k.equals("business_date")?day:values.get(k).toLocalDate()).toString());
                check(periods.size()==1,"E104",field,"无唯一财历期间");
                check(has(periods.getFirst(),"open"),"E105",field,"财历期间已关闭");
            }
            values.forEach((k,v)->r.put(k+"_at",iso(v.toInstant().atOffset(ZoneOffset.UTC))));
            var lock=values.get("lock");
            check(cutoff.isBefore(lock),"E109","cutoff",(shift>0?"节假日顺延后":"")+"申报须早于锁版，停止下发");
            check(!lock.isAfter(values.get("review")),"E109","review","评审不得早于锁版");
            r.put("result_value",Long.toString(lock.toLocalDate().toEpochDay()-cutoff.toLocalDate().toEpochDay()));
        } catch(DateTimeException e) { reject(r,"E109",field,"请使用有效日期、日号或带时区偏移的 ISO 时间"); }
    }
    protected void finish() {
        String msg="同版周期节点冲突，保留来源待核对";
        conflicts("bu cycle_id stage",r->!has(r,"code"),"cycle_id",msg);
        refs(msg);
        sort("cycle_id stage");
    }
}

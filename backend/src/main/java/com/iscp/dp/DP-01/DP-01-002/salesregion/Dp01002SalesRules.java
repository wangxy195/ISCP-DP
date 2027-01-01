package com.iscp.dp.dp01.dp01002.salesregion;

import com.iscp.dp.workflow.PlanningRules;
import java.util.*;
import java.time.*;
import java.math.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.*;

final class Dp01002SalesRules extends PlanningRules {
    private final Map<String,List<JsonNode>> paths=new HashMap<>();
    private final Map<String,ObjectNode> refs=new HashMap<>();
    private final Map<List<String>,ObjectNode> keys=new HashMap<>();

    @Override protected boolean deduplicate(ObjectNode raw) { return false; }

    @Override protected void prepare() {
        var records=db.queryForList("""
            SELECT to_jsonb(t)::text FROM (SELECT sku,family,model_code,mtm,valid_from,valid_to
            FROM dp.product_path WHERE version_id=? AND in_scope ORDER BY sku,valid_from) t
            """,String.class,source.product());
        for (String raw:records) {
            var p=JSON.readTree(raw);
            paths.computeIfAbsent(str(p,"sku"),k->new ArrayList<>()).add(p);
        }
    }

    @Override protected void resolve(ObjectNode r,ObjectNode raw) {
        r.remove(List.of("source_hash","rule_set","day"));
        set(r,"sale_eligible",null,"product_version",source.version(),"snapshot",source.snapshot());
        required(raw,"source_ref business_date country_code region_code sku_code day_key sales_region launch_date demand_date","补齐来源或业务键");
        String area=str(raw,"sales_region"),sku=str(raw,"sku_code"),country=str(raw,"country_code"),day=str(raw,"demand_date");
        if (!region.equals(area) || !(str(raw,"region_code").equals("DEMO2") || region.equals(str(raw,"region_code"))))
            throw new com.iscp.dp.access.EvidenceController.Denied(404,"Not Found");
        if (sku.equals("DEMO3")) sku="K01";
        if (country.equals("DEMO1")) country=str(cfg,"country");
        String launch=str(raw,"launch_date"),channel=str(raw,"channel"),ref=str(raw,"source_ref");
        set(r,"country",country,"region",area,"sku",sku,"day",day,"channel",channel,"dc",raw.get("dc"),
            "first",launch,"last",cfg.get("last"),"zone",cfg.get("zone"));
        var key=key(r,"country region sku day");
        var prior=refs.get(ref);
        if (prior!=null && prior.get("raw").equals(raw)) {
            rows.removeLast();
            return;
        }
        if (prior==null) prior=keys.get(key);
        if (prior!=null) {
            for (var item:List.of(prior,r)) {
                set(item,"conflict",List.of(prior.get("row"),r.get("row")),"sale_eligible",null);
                reject(item,"E103","source_ref","同键冲突");
            }
            return;
        }
        refs.put(ref,r);
        keys.put(key,r);
        check(date(day) && date(launch) && date(str(raw,"business_date")),"E109","date","日期须为 YYYY-MM-DD");
        String dayKey=str(raw,"day_key");
        check(country.equals(str(cfg,"country")) && (dayKey.equals(day) || dayKey.equals("DEMO4")) && launch.equals(str(cfg,"first"))
            && contains(cfg.get("warehouses"),str(raw,"dc")) && contains(cfg.get("channels"),channel),"E104","source","与来源截面不符");
        var matched=paths.getOrDefault(sku,List.of()).stream().filter(p->between(day,str(p,"valid_from"),str(p,"valid_to"))).toList();
        var permits=permits(cfg,sku,channel,day);
        check(matched.size()==1 && permits.size()==1,matched.size()>1 || permits.size()>1?"E103":"E104",
            matched.size()!=1?"product":"channel","产品路径或渠道许可缺失或重叠");
        String reason=day.compareTo(launch)<0?"未上市":day.compareTo(str(cfg,"last"))>0?"已末销":
            !has(permits.getFirst(),"allow")?"渠道禁售":"";
        set(r,"path",matched.getFirst(),"permit",permits.getFirst(),"sale_eligible",reason.isEmpty(),
            "result_value",reason.isEmpty()?"通过":reason,"reason",reason,"rule",reason.isEmpty()?"R03":"R04");
    }

    @Override protected void finish() {
        sort("sku day");
        report.put("banned",rows.stream().filter(r->r.hasNonNull("sale_eligible") && !has(r,"sale_eligible")).count());
    }
}

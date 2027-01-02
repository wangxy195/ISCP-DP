package com.iscp.dp.dp02.dp02006.lifecycle;

import com.iscp.dp.workflow.RevisionRules;
import java.util.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.ObjectNode;

final class Dp02006LifecycleRules extends RevisionRules {
    private static final String KEY="product_code region_code lifecycle_node";
    private static final String DATES="launch_date end_date evaluation_date";
    private final Map<String,List<JsonNode>> paths=new HashMap<>();

    Dp02006LifecycleRules() {
        super(KEY,"day "+DATES+" approval_status replacement_product event_type reversal_ref");
    }

    @Override protected void prepare() {
        for (var path:cfg.path("paths"))
            paths.computeIfAbsent(str(path,"sku"),k->new ArrayList<>()).add(path);
    }

    @Override protected void resolve(ObjectNode row,ObjectNode raw) {
        normalize(row,raw,KEY,"K01","CN-E","W01");
        copy(row,raw,DATES+" approval_status replacement_product change_seq event_type reversal_ref updated_at received_at");
        set(row,"snapshot",source.snapshot(),"product_version",source.version(),"cutoff",cfg.get("cutoff"));
        required(raw,"source_ref business_date "+KEY+" "+DATES+" approval_status change_seq event_type",
            "请补齐来源、业务日、产品、区域、节点、三项日期、批准状态和修订信息");
        check(region.substring(region.indexOf(':')+1).equals(str(row,"region_code")),"E104","region_code","节点与授权区域不符");
        validateRevision(row,raw);
        check(Set.of("APPROVED","PENDING","REJECTED").contains(str(row,"approval_status")),
            "E109","approval_status","批准状态无效");
        for (String k:DATES.split(" "))
            check(str(row,k).length()==10 && date(str(row,k)),"E109",k,"请提供有效日期 YYYY-MM-DD");
    }

    @Override protected boolean eligible(ObjectNode row) {
        return "APPROVED".equals(str(row,"approval_status"));
    }

    private boolean mapped(String sku,String day) {
        return paths.getOrDefault(sku,List.of()).stream()
            .filter(p->between(day,str(p,"start"),str(p,"end"))).count()==1;
    }

    private void freeze(ObjectNode row,String field,String reason) {
        set(row,"rule","R04","phase_code","FROZEN");
        reject(row,"E104",field,reason+"，冻结该波次自动发布");
    }

    @Override protected void effectiveRevision(ObjectNode row) {
        if ("REVERSAL".equals(str(row,"event_type"))) {
            set(row,"phase_code","REVERSED","result_value","已冲销","inverted",false);
            return;
        }
        String start=str(row,"launch_date"),end=str(row,"end_date"),day=str(row,"evaluation_date");
        boolean inverted=start.compareTo(end)>0;
        row.put("inverted",inverted);
        if (inverted) {
            freeze(row,"launch_date","上市日晚于截止日");
            return;
        }
        String sku=str(row,"product_code"),next=str(row,"replacement_product");
        if (!mapped(sku,str(row,"day"))) {
            reject(row,"E104","product_code","业务发生日无唯一有效产品路径");
        } else if (!next.isEmpty() && (sku.equals(next) || !mapped(next,str(row,"day")))) {
            reject(row,"E104","replacement_product","替代产品须不同且具有有效产品路径");
        } else if (day.compareTo(start)<0) set(row,"phase_code","PRE_LAUNCH","result_value","未上市");
        else if (day.compareTo(end)>0) set(row,"phase_code","RETIRED","result_value","退市");
        else set(row,"phase_code","ON_SALE","result_value","在售");
    }

    @Override protected void finish() {
        super.finish();
        // Closed intervals. The furthest end also covers nested waves.
        for (var waves:groups("product_code region_code",r->!has(r,"code") && !"REVERSAL".equals(str(r,"event_type")))) {
            waves.sort(Comparator.comparing(r->str(r,"launch_date")));
            ObjectNode longest=null;
            for (var wave:waves) {
                if (longest!=null && str(wave,"launch_date").compareTo(str(longest,"end_date"))<=0) {
                    freeze(longest,"lifecycle_node","区域波次有效期重叠");
                    freeze(wave,"lifecycle_node","区域波次有效期重叠");
                }
                if (longest==null || str(wave,"end_date").compareTo(str(longest,"end_date"))>0) longest=wave;
            }
        }
    }
}

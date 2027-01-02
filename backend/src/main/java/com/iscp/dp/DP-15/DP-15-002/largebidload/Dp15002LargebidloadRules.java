package com.iscp.dp.dp15.dp15002.largebidload;

import com.iscp.dp.workflow.PlanningRules;
import java.math.BigDecimal;
import java.util.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.ObjectNode;

final class Dp15002LargebidloadRules extends PlanningRules {
    private final Map<String,JsonNode> projects=new HashMap<>();
    private final Map<String,JsonNode> factories=new HashMap<>();

    private final Set<String> ambiguous=new HashSet<>();

    @Override protected void prepare() {
        for (var p:cfg.path("projects")) {
            String key=projectKey(str(p,"project_id"),str(p,"delivery_batch"));
            if (projects.putIfAbsent(key,p)!=null) ambiguous.add(key);
        }
        for (var f:cfg.path("factories")) {
            String key=projectKey(str(f,"project_id"),str(f,"delivery_batch"))+"\u001f"+str(f,"plant_code");
            factories.put(key,f);
        }
    }

    @Override protected void resolve(ObjectNode row,ObjectNode raw) {
        normalize(row,raw,"project_id plant_code delivery_batch","P200","PLANT-A","D03");
        copy(row,raw,"largebid_total plant_name included_consensus");
        set(row,"snapshot",source.snapshot(),"upstream_source",cfg.get("upstream_source"),"unit",cfg.get("unit"),
            "cutoff",cfg.get("cutoff"),"load_id",cfg.get("load_id"),"load_mode",cfg.get("load_mode"));
        required(raw,"source_ref business_date project_id plant_code delivery_batch largebid_total plant_name included_consensus",
            "请填写来源引用、项目、指定厂、交付批次、大单总量、厂名和已含共识");
        check(date(str(raw,"business_date")),"E104","business_date","业务日必须是有效日期");
        check(!ambiguous.contains(projectKey(str(row,"project_id"),str(row,"delivery_batch"))),"E103","project_id","项目交付批次匹配多个标段或转单行");
        validateQuantity(row,"largebid_total");
        var amount=new BigDecimal(str(row,"largebid_total"));
        check(amount.signum()>0,"E109","largebid_total","大单总量必须大于零");
        var project=projects.get(projectKey(str(row,"project_id"),str(row,"delivery_batch")));
        check(project!=null,"E104","project_id","DP-03-002 截面中没有匹配的项目交付批次");
        var forecast=project.path("forecast_qty").decimalValue();
        check(amount.compareTo(forecast)==0,"E103","largebid_total","大单总量与 DP-03-002 项目截面不一致");
        var factory=factories.get(projectKey(str(row,"project_id"),str(row,"delivery_batch"))+"\u001f"+str(row,"plant_code"));
        check(factory!=null,"E104","plant_code","指定厂不在项目制造资格截面中，整笔项目挂起");
        String day=str(raw,"business_date");
        check(day.compareTo(str(factory,"valid_from"))>=0 && day.compareTo(str(factory,"valid_to"))<0,
            "E104","plant_code","指定厂制造资格在业务日无效或已过期，整笔项目挂起");
        check(factory.path("eligible").asBoolean(),"E104","plant_code","指定厂未取得制造资格，整笔项目挂起");
        check(str(row,"plant_name").equals(str(factory,"plant_name")),"E103","plant_name","指定厂编码与厂名不一致");
        String consensus=str(row,"included_consensus");
        check(Set.of("是","否").contains(consensus),"E104","included_consensus","已含共识必须明确选择是或否");
        boolean included=consensus.equals("是");
        BigDecimal ordinary=included?forecast.subtract(amount):forecast;
        set(row,"bid_id",str(project,"bid_id"),"conversion_line",str(project,"conversion_line"),
            "opportunity_id",str(project,"opportunity_id"),"reserved_qty",number(amount),
            "ordinary_base_qty",number(ordinary),"increment_qty",number(included?BigDecimal.ZERO:amount),
            "disposition",included?"已含于大单，从普通分厂基数扣除":"独立增量，保留普通分厂基数",
            "rule","R03","decision","已核实","result_value",number(amount));
    }

    @Override protected void finish() {
        for (var group:groups("project_id plant_code delivery_batch",r->!has(r,"code")))
            if (group.size()>1) conflict(group,"source_ref","同项目、指定厂和交付批次存在重复异值输入");
        refs("来源引用冲突");
        conflicts("project_id delivery_batch",r->!has(r,"code"),"plant_code","同一批次不能向多个工厂重复保留全量");
        for (var group:groups("project_id",r->has(r,"project_id"))) {
            if (group.stream().noneMatch(r->has(r,"code"))) continue;
            for (var row:group) {
                if (!has(row,"code")) reject(row,"E104","project_id","同项目存在异常，整笔挂起");
                row.remove(List.of("reserved_qty","ordinary_base_qty","increment_qty"));
                set(row,"decision","挂起","disposition","整笔项目挂起");
            }
        }
        sort("project_id plant_code delivery_batch");
    }

    private static String projectKey(String project,String batch) { return project+"\u001f"+batch; }
}

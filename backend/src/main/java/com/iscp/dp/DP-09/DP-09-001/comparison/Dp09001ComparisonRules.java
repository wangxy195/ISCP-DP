package com.iscp.dp.dp09.dp09001.comparison;

import com.iscp.dp.workflow.PlanningRules;
import java.util.*;
import java.time.*;
import java.math.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.*;

final class Dp09001ComparisonRules extends PlanningRules {
    private final Map<String,JsonNode> facts=new TreeMap<>();
    protected void prepare() {
        var lineage=report.putObject("lineage");
        copy(lineage,cfg,"parent_version cutoff parameters");
        set(lineage,"master_snapshot",source.snapshot(),"source_id",source.id(),"snapshot",source.upstream().id(),"source_hash",source.hash());
        for(var f:cfg.path("facts")) facts.put(str(f,"leaf"),f);
        if(preview || inputs.isEmpty()) return;
        var touched=new HashSet<String>();
        for(var raw:inputs) touched.add(str(raw,"leaf_key").equals("DEMO3")?"K01":str(raw,"leaf_key"));
        inputs=inputs.deepCopy();
        facts.forEach((leaf,f)->{
            if(!touched.contains(leaf)) inputs.add(obj("source_ref","COPY-"+leaf,"business_date",cfg.get("day"),
                "parent_version",cfg.get("parent_version"),"range_id",cfg.get("scope"),"leaf_key",leaf,
                "base_qty",f.get("quantity"),"derived_qty",f.get("quantity"),"relation","同一叶键"));
        });
    }
    protected void reject(ObjectNode r,String code,String field,String reason) {
        super.reject(r,code,field,reason);
        set(r,"result_value",null,"change_type","未核实");
        r.remove("conflict_count");
    }
    protected void resolve(ObjectNode r,ObjectNode raw) {
        r.setAll((ObjectNode)report.get("lineage"));
        r.put("inherited",false);
        normalize(r,raw,"parent_version range_id leaf_key","V01","EAST","K01");
        required(raw,"source_ref business_date parent_version range_id leaf_key relation","请补齐来源、业务日、业务键及比较范围");
        for(String k:List.of("parent_version","range_id","day"))
            check(str(r,k).equals(str(cfg,k.equals("range_id")?"scope":k)),"E104",k,"与固定基版或截止范围不一致");
        String leaf=str(r,"leaf_key");
        check(contains(cfg.path("leaves"),leaf),"E104","leaf_key","未在主数据快照中找到叶键");
        var fact=facts.get(leaf);
        for(String k:List.of("base_qty","derived_qty")) validateQuantity(raw,k);
        BigDecimal base=has(raw,"base_qty")?new BigDecimal(str(raw,"base_qty")):null;
        BigDecimal child=has(raw,"derived_qty")?new BigDecimal(str(raw,"derived_qty")):null;
        if(fact!=null) check(base!=null && base.compareTo(new BigDecimal(str(fact,"quantity")))==0,"E104","base_qty","基版量与截止截面不符");
        else check(base==null,"E104","base_qty","基版中不存在该叶键");
        check(child!=null || fact!=null,"E104","derived_qty","两侧均无记录，不能判定版本差");
        String relation=fact==null?"新增":child==null?"删除":"同一叶键";
        check(str(raw,"relation").equals(relation),"E104","relation","请明确选择新增、删除或同一叶键，空值不能当作零");
        set(r,"base_qty",base==null?null:number(base),"derived_qty",child==null?null:number(child),
            "fact_ref",fact==null?null:fact.get("ref"),"inherited",fact!=null&&child!=null);
        if(base==null || child==null) set(r,"rule","R04","change_type",relation,"result_value",null,"reason",fact==null?"基版无该叶键":"派生版移除此叶键");
        else set(r,"change_type",base.compareTo(child)==0?"不变":"变化","result_value",number(child.subtract(base)));
    }
    protected void finish() {
        var leaves=groups("leaf_key",r->!has(r,"code"));
        String msg="来源或叶键重复，不能重复计量";
        refs(msg);
        for(var group:leaves) conflict(group,"leaf_key",msg);
        sort("leaf_key");
    }
}

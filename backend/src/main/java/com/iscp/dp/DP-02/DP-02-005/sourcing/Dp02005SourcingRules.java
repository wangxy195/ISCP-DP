package com.iscp.dp.dp02.dp02005.sourcing;

import com.iscp.dp.workflow.RevisionRules;
import java.math.BigDecimal;
import java.util.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.ObjectNode;

/** Reference signals only. Qualification and allocation belong to DP-16. */
final class Dp02005SourcingRules extends RevisionRules {
    private static final String KEY="source_code product_code candidate_plant supply_period";
    private static final String PATH="source_code product_code plant";
    private final Map<List<String>,List<JsonNode>> paths=new HashMap<>();

    Dp02005SourcingRules() {
        super(KEY,"day plant source_hint available_qty event_type reversal_ref");
    }

    @Override protected void prepare() {
        for (var path:cfg.path("paths"))
            paths.computeIfAbsent(key(path,PATH),k->new ArrayList<>()).add(path);
    }

    @Override protected void resolve(ObjectNode row,ObjectNode raw) {
        normalize(row,raw,KEY,"EXT01","K01","A01","2027-W13");
        copy(row,raw,"plant change_seq event_type reversal_ref updated_at received_at");
        set(row,"snapshot",source.snapshot(),"product_version",source.version(),"unit",cfg.get("unit"),"cutoff",cfg.get("cutoff"));
        required(raw,"source_ref business_date "+KEY+" change_seq event_type plant source_hint available_qty",
            "请补齐来源引用、业务日、四项业务键、序号、工厂、建议及外部可供");
        boolean reversal=validateRevision(row,raw);
        check(str(row,"candidate_plant").equals(str(row,"plant")),"E109","plant","建议工厂与候选厂不一致");
        String text=str(raw,"source_hint");
        check(text.matches("[0-9]{1,3}([.][0-9]{1,8})?%?"),"E109","source_hint","请填写 0 至 1 的小数或百分数");
        var rate=text.endsWith("%")?new BigDecimal(text.substring(0,text.length()-1)).movePointLeft(2):new BigDecimal(text);
        check(rate.compareTo(BigDecimal.ONE)<=0,"E109","source_hint","供源建议不得超过 100%");
        validateQuantity(raw,"available_qty");
        var qty=new BigDecimal(str(raw,"available_qty"));
        check(qty.signum()>=0,"E109","available_qty","外部可供不得为负");
        check(!reversal || (rate.signum()==0 && qty.signum()==0),"E109","reversal_ref","撤销建议时比例和外部可供均须为零");
        set(row,"source_hint",number(rate),"hint_display",number(rate.movePointRight(2))+"%","available_qty",number(qty));
    }

    @Override protected void effectiveRevision(ObjectNode row) {
        if ("REVERSAL".equals(str(row,"event_type"))) {
            set(row,"path_status","已冲销","result_value","0");
            return;
        }
        String day=str(row,"day");
        var matches=paths.getOrDefault(key(row,PATH),List.of()).stream()
            .filter(p->between(day,str(p,"start"),str(p,"end"))).toList();
        if (matches.size()!=1) {
            set(row,"rule","R04","path_status","不可采用","invalid_path",true);
            reject(row,"E104","plant",matches.isEmpty()?"建议厂无有效路径，不可采用":"建议厂存在多条有效路径，不可采用");
            return;
        }
        var match=matches.getFirst();
        set(row,"path_status","待核对","invalid_path",false,"valid_from",match.get("start"),
            "valid_to",match.get("end"),"result_value","0");
    }
}

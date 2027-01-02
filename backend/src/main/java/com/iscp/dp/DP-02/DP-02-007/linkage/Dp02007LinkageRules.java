package com.iscp.dp.dp02.dp02007.linkage;

import com.iscp.dp.workflow.RevisionRules;
import java.math.BigDecimal;
import java.util.*;
import tools.jackson.databind.node.ObjectNode;

/** Only the source snapshot can authorize an allocation. Never infer inventory from flows. */
final class Dp02007LinkageRules extends RevisionRules {
    private static final String KEY="order_line shipment_line pos_ref";
    private static final String QTY="ordered_qty shipped_qty pos_qty";
    private final Map<List<String>,BigDecimal> shares=new HashMap<>();

    Dp02007LinkageRules() { super(KEY,"day "+QTY+" event_type reversal_ref"); }

    @Override protected void prepare() {
        for (var bridge:cfg.path("bridges"))
            shares.put(key(bridge,KEY+" business_date"),new BigDecimal(str(bridge,"link_share")));
    }

    @Override protected void resolve(ObjectNode row,ObjectNode raw) {
        normalize(row,raw,KEY,"O01","H01","P01");
        copy(row,raw,"change_seq event_type reversal_ref updated_at received_at");
        set(row,"snapshot",source.snapshot(),"upstream",cfg.get("upstream"),"unit",cfg.get("unit"),"cutoff",cfg.get("cutoff"));
        required(raw,"source_ref business_date "+KEY+" "+QTY+" change_seq event_type","请补齐来源、业务日、交易三键及各阶段数量");
        validateRevision(row,raw);
        for (String field:QTY.split(" ")) {
            validateQuantity(raw,field);
            var value=new BigDecimal(str(raw,field));
            check(value.signum()>=0,"E109",field,"阶段数量不得为负，撤销请使用冲销事件");
            row.put(field,number(value));
        }
    }

    @Override protected void effectiveRevision(ObjectNode row) {
        if ("REVERSAL".equals(str(row,"event_type"))) {
            set(row,"link_status","已冲销","unlinked",false,"result_value","0");
            return;
        }
        var share=shares.get(key(row,KEY+" day"));
        if (share==null) {
            set(row,"link_status","缺少授权","unlinked",true);
            reject(row,"E104","link_share","业务日无授权桥接，停止关联");
            return;
        }
        row.put("link_share",number(share));
    }

    private BigDecimal qty(ObjectNode row,String field) { return new BigDecimal(str(row,field)); }

    // Validate each original ticket independently. Record its residual only once, on the first sorted link.
    private void allocate(String ticket,String amount,String residual) {
        for (var group:groups(ticket,r->has(r,"link_share"))) {
            var first=group.getFirst();
            var total=group.stream().map(r->qty(r,"link_share")).reduce(BigDecimal.ZERO,BigDecimal::add);
            boolean inconsistent=group.stream().anyMatch(r->!str(first,amount).equals(str(r,amount))
                || !str(first,"day").equals(str(r,"day")));
            if (inconsistent || total.compareTo(BigDecimal.ONE)>0) {
                for (var r:group) {
                    set(r,"rule","R04","link_status","停止关联","unlinked",true);
                    reject(r,"E103",ticket,inconsistent?"同票业务日或原票量冲突":"分摊份额合计超过原票量，停止关联");
                }
                continue;
            }
            var remaining=BigDecimal.ONE.subtract(total);
            for (var r:group) {
                r.put(residual,r==first?number(qty(first,amount).multiply(remaining)):"0");
                if (remaining.signum()>0) r.put("unlinked",true);
            }
        }
    }

    @Override protected void finish() {
        super.finish();
        allocate("shipment_line","shipped_qty","unexplained_shipped");
        allocate("pos_ref","pos_qty","unexplained_pos");
        for (var r:rows) {
            if (has(r,"code") || !has(r,"link_share")) continue;
            var share=qty(r,"link_share");
            var shipped=qty(r,"shipped_qty").multiply(share);
            var sold=qty(r,"pos_qty").multiply(share);
            boolean partial=has(r,"unlinked");
            set(r,"linked_shipped",number(shipped),"linked_pos",number(sold),
                "result_value",number(shipped.subtract(sold)),"unlinked",partial,
                "link_status",share.signum()==0?"未关联":partial?"部分关联":"已关联");
            if (partial) r.put("reason","关联份额未覆盖原票，未解释量不计作销量");
        }
    }
}

package com.iscp.dp.dp01.dp01003.channel;

import com.iscp.dp.workflow.PlanningRules;
import java.util.*;
import java.time.*;
import java.math.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.*;

final class Dp01003ChannelsRules extends PlanningRules {
    private final Map<List<String>,JsonNode> originals=new HashMap<>();

    @Override protected void prepare() {
        var ids=new HashSet<UUID>();
        for (var raw:inputs) if ("退货".equals(str(raw,"transaction_type"))) {
            try { ids.add(UUID.fromString(str(raw,"original_version"))); }
            catch (IllegalArgumentException ignored) { }
        }
        if (ids.isEmpty()) return;
        db.query("""
            SELECT e.version_id,e.payload->>'result_hash',c.evidence::text FROM dp.sale_event e
            JOIN dp.sale_check c ON c.version_id=e.version_id AND c.id=(e.payload->>'report_id')::uuid
            WHERE e.model=? AND e.region=? AND e.version_id=ANY(?)
            """,ps->{
                ps.setString(1,scope);
                ps.setString(2,region);
                ps.setArray(3,ps.getConnection().createArrayOf("uuid",ids.toArray()));
            },rs->{
                var proof=JSON.readTree(rs.getString(3));
                if (com.iscp.dp.workflow.SnapshotDigest.digest(proof).equals(rs.getString(2)))
                    for (var row:proof.get("rows")) if (!"退货".equals(str(row,"transaction_type")))
                        originals.put(List.of(rs.getString(1),str(row,"transaction_line")),row);
            });
    }

    @Override protected void reject(ObjectNode r,String code,String field,String reason) {
        super.reject(r,code,field,reason);
        r.putNull("channel_id").putNull("path");
    }

    @Override protected void resolve(ObjectNode r,ObjectNode raw) {
        copy(r,raw,"transaction_line transaction_type store_id");
        String txn=str(raw,"transaction_line"),day=str(r,"day"),store=str(raw,"store_id"),type=str(raw,"transaction_type");
        set(r,"ticket_id",has(raw,"ticket_id")?str(raw,"ticket_id"):txn,"region",region.substring("channel:".length()),
            "snapshot",source.snapshot(),"upstream",source.upstream().id());
        required(raw,"source_ref business_date transaction_line channel_key day_key store_id transaction_type","补齐来源或业务键");
        String dayKey=str(raw,"day_key");
        check(date(day) && (dayKey.equals("DEMO3") || dayKey.equals(day)),"E109","business_date","日期或日键不匹配");
        if (type.equals("退货")) {
            r.put("basis","原交易");
            var original=originals.get(key(raw,"original_version original_line"));
            check(original!=null && str(original,"day").compareTo(day)<=0 && store.equals(str(original,"store_id")),
                "E104","original_line","请核对原交易、门店、日期和已确认版本");
            check(!txn.equals(str(raw,"original_line")),"E103","transaction_line","退货行不能复用原交易行编码");
            copy(r,raw,"original_version original_line");
            copy(r,original,"channel_id result_value path");
            set(r,"original_hash",original.get("source_hash"),"original_snapshot",original.get("snapshot"),
                "original_source",original.get("source_id"),"original_day",original.get("day"));
            return;
        }
        check(contains(cfg.get("transaction_types"),type),"E104","transaction_type","交易类型不在当前主档");
        check(!has(raw,"original_line") && !has(raw,"original_version"),"E104","transaction_type","仅退货可引用原交易");
        check(cfg.path("stores").has(store),"E104","store_id","门店不在当前主档");
        String leaf=str(raw,"channel_id").toUpperCase(Locale.ROOT);
        r.put("basis",leaf.isEmpty()?"有效门店映射":"交易明细");
        if (leaf.isEmpty()) {
            var hits=effective(cfg.get("stores").get(store),day);
            set(r,"matches",hits);
            if (hits.size()>1) set(r,"rule","R04","warning","W201","manual",true);
            check(hits.size()==1,"E104","channel_id",hits.isEmpty()?"无有效门店映射":"同级渠道多重命中，转人工，不并记");
            leaf=at(hits.getFirst(),2);
        }
        String channel=str(raw,"channel_key").toUpperCase(Locale.ROOT);
        var path=cfg.path("leaves").get(leaf);
        check(path!=null && (channel.equals("DEMO2") || channel.equals(leaf)),"E104","channel_id","非叶渠道或渠道键不匹配");
        var hits=permits(source.upstream().config(),"*",at(path,1),day);
        check(hits.size()==1 && has(hits.getFirst(),"allow"),"E104","channel_id","区域渠道许可缺失、禁用或重叠");
        set(r,"channel_id",leaf,"result_value",at(path,0),"path",List.of("全部渠道",at(path,2),leaf),"permit",hits.getFirst());
    }

    @Override protected void finish() {
        String reason="同键异值，原始行保留待核对";
        conflicts("transaction_line",r->!str(r,"code").equals("E102"),"transaction_line",reason);
        refs(reason);
        sort("day transaction_line");
    }
}

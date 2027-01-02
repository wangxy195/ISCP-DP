package com.iscp.dp.workflow;

import java.time.*;
import java.util.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.ObjectNode;

/** Sequence and cutoff controls shared by revision-based inbound feeds. */
public abstract class RevisionRules extends PlanningRules {
    private final String keys,values;
    private int duplicates;

    protected RevisionRules(String keys,String values) {
        this.keys=keys;
        this.values=values;
    }

    protected boolean eligible(ObjectNode row) { return true; }
    protected abstract void effectiveRevision(ObjectNode row);
    protected boolean reversalMatches(ObjectNode reversal,ObjectNode original) { return true; }

    protected boolean validateRevision(ObjectNode row,ObjectNode raw) {
        check(str(raw,"change_seq").matches("[1-9][0-9]{0,8}"),"E109","change_seq","修订序号须为正整数，最多九位");
        check(date(str(row,"day")),"E109","business_date","业务发生日无效");
        var cutoff=OffsetDateTime.parse(str(cfg,"cutoff"));
        check(!LocalDate.parse(str(row,"day")).isAfter(cutoff.atZoneSameInstant(ZoneId.of("Asia/Shanghai")).toLocalDate()),
            "E105","business_date","发生日晚于截面，须派生重述版");
        boolean reversal="REVERSAL".equals(str(raw,"event_type"));
        if (has(raw,"updated_at") || has(raw,"received_at") || seq(row)>1 || reversal) {
            required(raw,"updated_at received_at","修订与冲销须提供来源更新和接收时间");
            for (String field:List.of("updated_at","received_at")) {
                try { timestamp(str(raw,field)); }
                catch (DateTimeException ex) { throw new Rejected("E109",field,"请提供带时区的时间"); }
            }
            var received=timestamp(str(raw,"received_at"));
            check(!timestamp(str(raw,"updated_at")).isAfter(received),"E109","received_at","接收不得早于来源更新");
            check(!received.isAfter(cutoff),"E105","received_at","晚到记录须派生重述版");
        }
        if (reversal) required(raw,"reversal_ref","冲销须指定原修订引用");
        else check("REVISION".equals(str(raw,"event_type"))&&!has(raw,"reversal_ref"),"E109","event_type","仅支持修订或冲销");
        return reversal;
    }

    private int seq(JsonNode row) { return Integer.parseInt(str(row,"change_seq")); }
    private void reconcile(List<ObjectNode> group,JsonNode previous) {
        var revisions=new TreeMap<Integer,ObjectNode>();
        for (var row:group) {
            var first=revisions.putIfAbsent(seq(row),row);
            if (first!=null) {
                if (!key(first,values).equals(key(row,values))) {
                    conflict(group,"change_seq","同一业务键的同序号修订内容冲突");
                    return;
                }
                duplicates++;
            }
        }
        revisions.values().removeIf(row->!eligible(row));
        if (revisions.isEmpty()) {
            for (var row:group) reject(row,"E104","approval_status","该波次尚无批准节点");
            return;
        }
        ObjectNode last=null;
        for (var row:revisions.values()) {
            if ("REVERSAL".equals(str(row,"event_type"))) {
                if (last==null || !"REVISION".equals(str(last,"event_type")) ||
                        !str(last,"source_ref").equals(str(row,"reversal_ref"))) {
                    reject(row,"E104","reversal_ref","缺少同键有效原修订，挂起待补");
                    return;
                }
                if (!reversalMatches(row,last)) {
                    reject(row,"E103","old_qty","冲销内容与原修订不符");
                    return;
                }
            }
            last=row;
        }
        var current=revisions.lastEntry().getValue();
        if (previous!=null && (seq(current)<seq(previous) || (seq(current)==seq(previous)
                && !key(current,values).equals(key(previous,values))))) {
            reject(current,"E103","change_seq","修订早于已确认版或与其同序号异值，请核对来源");
            return;
        }
        set(current,"events",group.stream().map(r->r.get("raw")).toList());
        effectiveRevision(current);
        for (var row:group) if (row!=current) row.put("absorbed",true);
    }

    @Override protected void finish() {
        duplicates=inputs.size()-rows.size();
        var old=new HashMap<List<String>,JsonNode>();
        for (var r:prior) old.put(key(r,keys),r);
        for (var group:groups(keys,r->!has(r,"code"))) {
            reconcile(group,old.get(key(group.getFirst(),keys)));
            if (group.stream().anyMatch(r->has(r,"code"))) {
                for (var r:group) if (!has(r,"code")) reject(r,"E104",keys.split(" ")[0],"同键修订须一起重检");
            }
        }
        rows.removeIf(r->has(r,"absorbed"));
        sort(keys);
    }

    @Override protected int duplicates() { return duplicates; }
}

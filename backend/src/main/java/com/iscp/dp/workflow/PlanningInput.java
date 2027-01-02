package com.iscp.dp.workflow;

import java.util.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.*;

final class PlanningInput {
    private static final JsonMapper JSON=JsonMapper.builder().build();
    private static final List<String> COMMON=List.of("version_id","source_id","lines","report_id","task_id",
        "task_rev","note","recipient","decision","event_id","target","outcome");
    private static final Set<String> BOOL=Set.of("replace_snapshot","edit_leaf","mbg_confirm");
    private final String prefix;
    private final List<String> fields;
    private final Map<String,String> aliases=new HashMap<>();
    final String consumer;

    PlanningInput(String prefix,String consumer,String fields) {
        this.prefix=prefix;
        this.consumer=consumer;
        this.fields=List.of(("source_ref business_date "+fields).split(" "));
        String[] names=(prefix.isEmpty() || prefix.equals("attainment:") || prefix.equals("ledger:") || prefix.equals("sourcing:") || prefix.equals("independent:")?"k01 k02 k03 k04 x01 x02 x03":"k01 k02 k03 x01 x02 x03").split(" ");
        for (int i=0;i<names.length;i++) aliases.put(names[i],this.fields.get(i+2));
    }

    boolean traced() { return Set.of("quality:","comparison:","audit:","boxload:","largebidload:","largebid:","opportunity:","attainment:","ledger:","cleaning:","linkage:","lifecycle:","sourcing:","independent:","orders:").contains(prefix); }

    private static void valid(boolean ok) {
        if (!ok) throw new IllegalArgumentException("Invalid command");
    }

    ObjectNode normalize(JsonNode raw) {
        valid(raw.isObject());
        var line=JSON.createObjectNode();
        for (String field:fields) line.put(field,"");
        switch(prefix) {
            case "" -> line.put("channel","DIRECT").put("dc","DC-CN");
            case "customer:" -> line.put("unit","台");
            case "demand:" -> line.put("included",false);
            case "largebid:","opportunity:","attainment:","ledger:","cleaning:","linkage:" -> line.put("change_seq","1").put("event_type","REVISION");
            case "lifecycle:" -> line.put("approval_status","APPROVED").put("change_seq","1").put("event_type","REVISION");
            case "independent:","sourcing:" -> line.put("change_seq","1").put("event_type","REVISION");
            case "orders:" -> line.put("change_seq","1").put("event_type","SNAPSHOT").put("source_system","ERP-DEMO");
            case "calendar:" -> line.put("location","DC-CN");
            case "submission:" -> line.putNull("submitter").putNull("auditor").put("mode","计量");
        }
        for (var item:raw.properties()) {
            var value=item.getValue();
            String name=item.getKey(),field=aliases.getOrDefault(name,name);
            valid(fields.contains(field) && (name.equals(field) || !raw.has(field)));
            if (field.equals("included")) {
                String flag=value.asString("").toLowerCase(Locale.ROOT);
                valid(Set.of("true","false","1","0","on","off","yes","no","y","n","t","f").contains(flag));
                line.put(field,Set.of("true","1","on","yes","y","t").contains(flag));
            } else if (value.isNull() && line.get(field).isNull()) continue;
            else {
                valid(value.isString() || (value.isNumber() && (prefix.equals("customer:") ||
                    (prefix.equals("boxload:") && Set.of("cto_qty","mtm_qty").contains(field)) ||
                    (prefix.equals("largebidload:") && field.equals("largebid_total")) ||
                    (prefix.equals("largebid:") && Set.of("forecast_qty","converted_qty","cancel_qty","change_seq").contains(field)) ||
                    (prefix.equals("opportunity:") && Set.of("remaining_qty","win_rate","week_count","change_seq").contains(field)) ||
                    (prefix.equals("attainment:") && Set.of("due_qty","shipped_qty","next_qty","change_seq").contains(field)) ||
                    (prefix.equals("ledger:") && Set.of("shipped_qty","sold_qty","activated_qty","ordered_qty","inventory_qty","change_seq").contains(field)) ||
                    (prefix.equals("cleaning:") && Set.of("raw_qty","median_qty","change_seq").contains(field)) ||
                    (prefix.equals("linkage:") && Set.of("ordered_qty","shipped_qty","pos_qty","change_seq").contains(field)) ||
                    (prefix.equals("lifecycle:") && field.equals("change_seq")) ||
                    (prefix.equals("sourcing:") && Set.of("source_hint","available_qty","change_seq").contains(field)) ||
                    (prefix.equals("independent:") && Set.of("old_qty","new_qty","change_seq").contains(field)) ||
                    (prefix.equals("orders:") && Set.of("ordered_qty","shipped_qty","cancelled_qty","change_seq").contains(field)) ||
                    Set.of("quantity","units_per_box","ordinal","frozen","days_a","days_b","week_qty").contains(field))));
                String text=value.asString().strip();
                int max=Set.of("","channel:","customer:","demand:").contains(prefix)?128:64;
                if (prefix.equals("boxload:")) max=field.equals("source_ref")?128:64;
                if (prefix.equals("orders:")) max=switch(field) {
                    case "source_ref" -> 128;
                    case "shipment_id","reversal_ref" -> 80;
                    case "source_system" -> 32;
                    default -> 64;
                };
                if (prefix.equals("customer:") && Set.of("source_ref","sold_to_id","group_key","period").contains(field)) max=64;
                if (prefix.equals("channel:") && Set.of("source_ref","transaction_line","channel_key","day_key").contains(field)) max=64;
                if (prefix.equals("demand:") && Set.of("source_ref","origin","demand_type","unit","parent_ref").contains(field))
                    max=64;
                if (prefix.isEmpty() && Set.of("channel","dc").contains(field)) {
                    max=64;
                    valid(!text.isEmpty());
                }
                valid(text.codePointCount(0,text.length())<=max);
                line.put(field,text);
            }
        }
        return line;
    }

    ObjectNode command(ObjectNode raw) {
        var body=JSON.createObjectNode();
        for (String k:COMMON) body.putNull(k);
        body.put("note","");
        if (traced()) body.putNull("release_id").putNull("payload_digest");
        if (prefix.equals("largebidload:") || prefix.equals("boxload:")) body.put("incremental",false);
        if (prefix.equals("largebid:") || prefix.equals("opportunity:") || prefix.equals("attainment:") || prefix.equals("ledger:") || prefix.equals("cleaning:") || prefix.equals("linkage:") || prefix.equals("lifecycle:") || prefix.equals("orders:") || prefix.equals("sourcing:") || prefix.equals("independent:")) body.put("incremental",false);
        if (prefix.equals("template:")) body.put("mbg_confirm",false);
        if (prefix.equals("comparison:")) body.put("replace_snapshot",false).put("edit_leaf",false);
        for (var item:raw.properties()) {
            String k=item.getKey();
            var v=item.getValue();
            valid(body.has(k));
            if (BOOL.contains(k)||k.equals("incremental")) {
                valid(v.isBoolean());
                body.set(k,v);
            } else if (v.isNull()) valid(!k.equals("note"));
            else if (k.equals("lines")) {
                valid(v.isArray() && v.size()<=10000);
                var lines=body.putArray(k);
                for (var row:v) lines.add(normalize(row));
            } else if (k.equals("task_rev")) {
                valid(v.isIntegralNumber());
                body.set(k,v);
            } else {
                valid(v.isString());
                String value=v.asString().strip();
                switch(k) {
                    case "note" -> valid(value.length()<=500);
                    case "source_id","recipient" -> valid(!value.isEmpty() && value.length()<=64);
                    case "decision" -> valid(Set.of("confirm","return").contains(value));
                    case "target" -> valid(Set.of(consumer,"TASK-CACHE").contains(value));
                    case "outcome" -> valid(Set.of("failed","acked").contains(value));
                    case "payload_digest" -> valid(value.length()<=64);
                    default -> value=UUID.fromString(value).toString();
                }
                body.put(k,value);
            }
        }
        return body;
    }
}

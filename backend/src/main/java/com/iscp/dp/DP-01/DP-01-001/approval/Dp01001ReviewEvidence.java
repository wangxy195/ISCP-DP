package com.iscp.dp.dp01.dp01001.approval;

import com.iscp.dp.dp01.dp01001.imports.Dp01001Preflight;
import com.iscp.dp.dp01.dp01001.imports.Dp01001Digest;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.util.*;
import org.springframework.jdbc.core.JdbcTemplate;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.ObjectNode;

final class Dp01001ReviewEvidence {
    private static final String RULE="DP-01-001/P04-1";

    static class Failure extends RuntimeException {
        final int status;
        final Object detail;
        Failure(int status,Object detail) {
            this.status=status;
            this.detail=detail;
        }
    }

    static void require(boolean ok,String code) {
        if (ok) return;
        if (code.equals("E108")) throw new Failure(403,code);
        if (code.equals("E114")) throw new Failure(409,code);
        throw new Failure(Set.of("E107","E109","E110").contains(code)?409:422,Map.of("code",code));
    }

    static String fingerprint(JsonNode d) {
        return Dp01001Digest.digest(RULE,d.get("id"),d.get("base_id"),d.get("code"),d.get("rev"),
            d.get("window_from"),d.get("window_to"),d.get("catalog"),d.get("source_ref"),d.get("paths"),d.get("substitutions"));
    }

    static Object check(JdbcTemplate db,JsonNode draft,JsonNode policy) {
        var file=new StringBuilder("sku_code,mtm_code,valid_from,valid_to,reason\r\n");
        Map<String,List<JsonNode>> index=new HashMap<>();
        for (var p:draft.path("paths")) {
            index.computeIfAbsent(p.get("sku").asString(),k->new ArrayList<>()).add(p);
            var cells=new StringJoiner(",");
            for (String field:List.of("sku","mtm","valid_from","valid_to","reason"))
                cells.add("\""+p.path(field).asString("基版继承").replace("\"","\"\"")+"\"");
            file.append(cells).append("\r\n");
        }
        var report=new Dp01001Preflight(draft).check(file.toString().getBytes(StandardCharsets.UTF_8));
        var metrics=report.path("metrics");
        require(report.path("issues").isEmpty() && metrics.path("unique").equals(metrics.path("total")),"E104");
        var before=new TreeMap<String,BigDecimal>();
        var after=new TreeMap<String,BigDecimal>();
        var facts=policy.path("facts");
        var rows=new ArrayList<ObjectNode>();
        var seen=new HashMap<List<Object>,Integer>();
        BigDecimal moved=BigDecimal.ZERO,total=BigDecimal.ZERO;
        for (int i=0;i<facts.size();i++) {
            var f=facts.get(i);
            var old=seen.putIfAbsent(List.of(f.get("id"),f.path("part").asInt(1)),i);
            if (old!=null) {
                if (!facts.get(old).equals(f)) throw new Failure(422,Map.of("code","E113","rows",List.of(old+1,i+1)));
                continue;
            }
            require(!f.path("unsplit").asBoolean(false),"E111");
            String sku=f.get("sku").asString(),day=f.get("day").asString();
            var prior=db.queryForList("""
                SELECT family FROM dp.product_path WHERE version_id=? AND sku=? AND valid_from<=?::date
                AND valid_to>?::date AND in_scope
                """,String.class,draft.get("base_id").asLong(),sku,day,day);
            var hits=index.getOrDefault(sku,List.of()).stream().filter(p->p.get("valid_from").asString().compareTo(day)<=0
                && p.get("valid_to").asString().compareTo(day)>0).toList();
            require(prior.size()==1 && hits.size()==1,"E112");
            String src=prior.getFirst();
            String dst=draft.path("catalog").path("parents").get(hits.getFirst().get("mtm").asString()).get("family").asString();
            var qty=f.get("qty").decimalValue();
            before.merge(src,qty,BigDecimal::add);
            after.merge(dst,qty,BigDecimal::add);
            total=total.add(qty);
            if (!src.equals(dst)) moved=moved.add(qty);
            rows.add(((ObjectNode)f).deepCopy().put("before",src).put("after",dst));
        }
        require(!rows.isEmpty(),"E112");
        return Map.of("rule",RULE,"metrics",metrics,"warnings",report.get("warnings"),"facts",rows,
            "before",before,"after",after,"total",total,"moved",moved);
    }
}

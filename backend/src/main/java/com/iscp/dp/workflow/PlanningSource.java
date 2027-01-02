package com.iscp.dp.workflow;

import java.time.*;
import java.util.*;
import org.springframework.jdbc.core.JdbcTemplate;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.*;
import static com.iscp.dp.workflow.SnapshotDigest.digest;

public record PlanningSource(String id,long product,String version,String snapshot,ObjectNode config,
                             boolean valid,String hash,PlanningSource upstream) {
    private static final JsonMapper JSON=JsonMapper.builder().build();
    private static final Map<String,String> PARENTS=Map.ofEntries(
        Map.entry("attainment","orders:"),Map.entry("ledger","linkage:"),Map.entry("cleaning","linkage:"),Map.entry("linkage","orders:"),Map.entry("independent","demand:"),Map.entry("orders","demand:"),Map.entry("customer","channel:"),Map.entry("channel",""),Map.entry("demand","import:"),
        Map.entry("handover","customer:"),Map.entry("calendar",""),Map.entry("cycle","calendar:"),
        Map.entry("freeze","cycle:"),Map.entry("template","freeze:"),Map.entry("submission","cycle:"),
        Map.entry("comparison","freeze:"),Map.entry("audit","comparison:"));

    public ObjectNode visibleConfig(String prefix) {
        if (prefix.equals("quality:")) {
            var reduced=JSON.createObjectNode();
            for (String key:List.of("day","window","owner","cutoff")) reduced.set(key,config.get(key));
            return reduced;
        }
        if (prefix.equals("boxload:")) {
            var summary=JSON.createObjectNode();
            for (String key:List.of("cutoff","upstream","unit","load_id","subgeo","forecast_period","product_level","load_mode","included_mtm_qty","included_ref")) summary.set(key,config.get(key));
            return summary;
        }
        if (prefix.equals("largebidload:")) {
            var summary=JSON.createObjectNode();
            for (String key:List.of("cutoff","upstream_source","unit","load_id","load_mode")) summary.set(key,config.get(key));
            return summary;
        }
        if (prefix.equals("largebid:") || prefix.equals("opportunity:")) {
            var summary=JSON.createObjectNode();
            for (String key:List.of("cutoff","upstream","unit")) summary.set(key,config.get(key));
            return summary;
        }
        var copy=config.deepCopy();
        if (prefix.equals("cleaning:")) copy.remove("observations");
        if (prefix.equals("linkage:")) copy.remove("bridges");
        if (prefix.equals("lifecycle:") || prefix.equals("sourcing:")) copy.remove("paths");
        if (prefix.equals("audit:")) copy.remove("actions");
        return copy;
    }

    private static void cutoff(ObjectNode config,String kind) {
        Instant limit=OffsetDateTime.parse(config.path("cutoff").asString()).toInstant();
        String key=switch (kind) {
            case "audit" -> "actions";
            case "quality" -> "paths";
            default -> "facts";
        };
        var visible=JSON.createArrayNode();
        var latest=new LinkedHashMap<String,JsonNode>();
        for (var item:config.path(key)) {
            var at=OffsetDateTime.parse(item.get(kind.equals("audit")?"occurred_at":"at").asString()).toInstant();
            if (at.isAfter(limit)) continue;
            if (kind.equals("comparison")) {
                String leaf=item.get("leaf").asString();
                var prior=latest.get(leaf);
                if (prior==null || at.isAfter(OffsetDateTime.parse(prior.get("at").asString()).toInstant())) latest.put(leaf,item);
            } else visible.add(item);
        }
        latest.values().forEach(visible::add);
        config.set(key,visible);
    }

    /** Cache only for one request so a revoked source is checked again on the next operation. */
    public static class Reader {
        private final JdbcTemplate db;
        private final String scope;
        private final Map<List<String>,PlanningSource> cache=new HashMap<>();

        public Reader(JdbcTemplate db,String scope) {
            this.db=db;
            this.scope=scope;
        }

        public PlanningSource get(String region,String id) {
            var key=List.of(region,id);
            if (cache.containsKey(key)) return cache.get(key);
            // Match the representation of database-local timestamps in persisted hashes.
            var entries=db.queryForList("""
                SELECT s.product_id,v.version_code,v.snapshot_id,CASE WHEN s.region LIKE 'boxload:%' THEN
                    (SELECT ((to_jsonb(i)-'source_id')||jsonb_build_object('paths',coalesce((
                        SELECT jsonb_agg(jsonb_build_object('sku',p.sku,'family',p.family,'model_code',p.model_code,
                            'mtm',p.mtm,'valid_from',p.valid_from,'valid_to',p.valid_to)
                            ORDER BY p.model_code,p.mtm,p.sku)
                        FROM dp.product_path p WHERE p.version_id=s.product_id AND p.in_scope
                            AND p.valid_from < (i.forecast_period||'-01')::date + interval '1 month'
                            AND p.valid_to > (i.forecast_period||'-01')::date),'[]'::jsonb)))::text
                     FROM planning.boxload_source i WHERE i.source_id=s.id)
                    WHEN s.region LIKE 'largebidload:%' THEN
                    (SELECT ((to_jsonb(i)-'source_id')||jsonb_build_object(
                        'projects',coalesce((SELECT jsonb_agg(to_jsonb(p)-'source_id' ORDER BY p.bid_id,p.project_id,p.conversion_line)
                            FROM planning.largebid_project p WHERE p.source_id=i.upstream_source AND p.received_at<=i.cutoff),'[]'::jsonb),
                        'factories',coalesce((SELECT jsonb_agg((to_jsonb(f)-'source_id')||jsonb_build_object('delivery_batch',p.delivery_batch)
                            ORDER BY f.bid_id,f.project_id,f.conversion_line,f.plant_code)
                            FROM planning.largebidload_factory f JOIN planning.largebid_project p
                              ON p.source_id=i.upstream_source AND p.bid_id=f.bid_id AND p.project_id=f.project_id
                             AND p.conversion_line=f.conversion_line
                            WHERE f.source_id=i.source_id AND p.received_at<=i.cutoff),'[]'::jsonb)))::text
                     FROM planning.largebidload_source i WHERE i.source_id=s.id)
                    WHEN s.region LIKE 'largebid:%' THEN
                    (SELECT ((to_jsonb(i)-'source_id')||jsonb_build_object(
                        'projects',coalesce((SELECT jsonb_agg(to_jsonb(p)-'source_id' ORDER BY p.bid_id,p.project_id,p.conversion_line)
                            FROM planning.largebid_project p WHERE p.source_id=i.source_id AND p.received_at<=i.cutoff),'[]'::jsonb),
                        'conversions',coalesce((SELECT jsonb_agg((to_jsonb(c)-'source_id')||jsonb_build_object('order_qty',o.order_qty) ORDER BY c.conversion_ref)
                            FROM planning.largebid_conversion c JOIN planning.largebid_order o USING(source_id,order_ref)
                            JOIN planning.largebid_project p
                            USING(source_id,bid_id,project_id,conversion_line)
                            WHERE c.source_id=i.source_id AND c.received_at<=i.cutoff AND p.received_at<=i.cutoff),'[]'::jsonb)))::text
                     FROM planning.largebid_source i WHERE i.source_id=s.id)
                    WHEN s.region LIKE 'opportunity:%' THEN
                    (SELECT ((to_jsonb(i)-'source_id')||jsonb_build_object('projects',coalesce((
                        SELECT jsonb_agg(to_jsonb(p)-'source_id' ORDER BY p.opportunity_id,p.product_code)
                        FROM planning.opportunity_project p WHERE p.source_id=i.source_id AND p.received_at<=i.cutoff),'[]'::jsonb)))::text
                     FROM planning.opportunity_source i WHERE i.source_id=s.id)
                    WHEN s.region LIKE 'attainment:%' THEN
                    (SELECT ((to_jsonb(i)-'source_id')||jsonb_build_object('periods',coalesce((
                        SELECT jsonb_object_agg(p.target_period,to_jsonb(p)-'source_id'-'target_period' ORDER BY p.target_period)
                        FROM planning.attainment_period p WHERE p.source_id=i.source_id),'{}'::jsonb)))::text
                     FROM planning.attainment_source i WHERE i.source_id=s.id)
                    WHEN s.region LIKE 'ledger:%' THEN
                    (SELECT (to_jsonb(i)-'source_id')::text FROM planning.ledger_source i WHERE i.source_id=s.id)
                    WHEN s.region LIKE 'cleaning:%' THEN
                    (SELECT ((to_jsonb(i)-'source_id')||jsonb_build_object('observations',coalesce((
                        SELECT jsonb_agg(to_jsonb(o)-'source_id' ORDER BY o.sku_code,o.site_code,o.history_day)
                        FROM planning.cleaning_observation o WHERE o.source_id=i.source_id AND o.received_at<=i.cutoff),'[]'::jsonb)))::text
                     FROM planning.cleaning_source i WHERE i.source_id=s.id)
                    WHEN s.region LIKE 'linkage:%' THEN
                    (SELECT ((to_jsonb(i)-'source_id')||jsonb_build_object('bridges',coalesce((
                        SELECT jsonb_agg(to_jsonb(b)-'source_id' ORDER BY b.order_line,b.shipment_line,b.pos_ref,b.business_date)
                        FROM planning.linkage_bridge b WHERE b.source_id=i.source_id),'[]'::jsonb)))::text
                     FROM planning.linkage_source i WHERE i.source_id=s.id)
                    WHEN s.region LIKE 'lifecycle:%' THEN
                    (SELECT jsonb_build_object('cutoff',i.cutoff,'paths',coalesce((
                        SELECT jsonb_agg(jsonb_build_object('sku',p.sku,'start',p.valid_from,'end',p.valid_to)
                            ORDER BY p.sku,p.valid_from,p.valid_to)
                        FROM dp.product_path p WHERE p.version_id=s.product_id AND p.in_scope),'[]'::jsonb))::text
                     FROM planning.lifecycle_source i WHERE i.source_id=s.id)
                    WHEN s.region LIKE 'sourcing:%' THEN
                    (SELECT ((to_jsonb(i)-'source_id')||jsonb_build_object('paths',coalesce((
                        SELECT jsonb_agg(jsonb_build_object('source_code',p.source_code,'product_code',p.product_code,
                            'plant',p.plant,'start',greatest(p.valid_from,m.valid_from),'end',least(p.valid_to,m.valid_to))
                            ORDER BY p.source_code,p.product_code,p.plant,p.valid_from,m.valid_from)
                        FROM planning.sourcing_path p JOIN dp.product_path m ON m.version_id=s.product_id
                            AND m.sku=p.product_code AND m.in_scope AND m.valid_from<p.valid_to AND m.valid_to>p.valid_from
                        WHERE p.source_id=i.source_id),'[]'::jsonb)))::text
                     FROM planning.sourcing_source i WHERE i.source_id=s.id)
                    WHEN s.region LIKE 'independent:%' THEN
                    (SELECT (to_jsonb(i)-'source_id')::text FROM planning.independent_source i WHERE i.source_id=s.id)
                    WHEN s.region LIKE 'orders:%' THEN
                    (SELECT (to_jsonb(o)-'source_id')::text FROM planning.orders_source o WHERE o.source_id=s.id)
                    ELSE s.config::text END AS config,
                    s.active AND s.expires>now() AND s.available<=now() AS valid,
                    to_char(s.available,'YYYY-MM-DD HH24:MI:SS')||
                    CASE WHEN to_char(s.available,'US')='000000' THEN '' ELSE to_char(s.available,'.US') END||
                    to_char(s.available,'TZH:TZM') AS available,
                    to_char(s.expires,'YYYY-MM-DD HH24:MI:SS')||
                    CASE WHEN to_char(s.expires,'US')='000000' THEN '' ELSE to_char(s.expires,'.US') END||
                    to_char(s.expires,'TZH:TZM') AS expires
                FROM dp.sale_source s JOIN dp.product_version v ON v.id=s.product_id AND v.model=s.model
                WHERE s.id=? AND s.model=? AND s.region=? AND v.tenant='T-DEMO' AND v.bu='MBG'
                """,id,scope,region);
            if (entries.isEmpty()) throw new NoSuchElementException("Source unavailable");
            var s=entries.getFirst();
            long product=((Number)s.get("product_id")).longValue();
            String version=(String)s.get("version_code"),snapshot=(String)s.get("snapshot_id");
            var cfg=(ObjectNode)JSON.readTree((String)s.get("config"));
            Object start=s.get("available"),end=s.get("expires");
            boolean valid=Boolean.TRUE.equals(s.get("valid"));
            String hash=digest("DEMO-01",id,product,cfg,start,end);
            String[] parts=region.split(":",2);
            String kind=parts.length==1?"":parts[0];
            PlanningSource parent=null;
            if (kind.equals("largebidload")) {
                var upstream=get("largebid:"+parts[1],cfg.path("upstream_source").asString());
                valid&=upstream.valid && upstream.product==product && cfg.path("unit").equals(upstream.config.path("unit"))
                    && OffsetDateTime.parse(cfg.path("cutoff").asString()).isEqual(OffsetDateTime.parse(upstream.config.path("cutoff").asString()));
                hash=digest(hash,snapshot,version,upstream.hash);
            } else if (kind.equals("boxload") || kind.equals("largebid") || kind.equals("opportunity") || kind.equals("lifecycle") || kind.equals("sourcing")) {
                hash=digest("DEMO-01",id,product,snapshot,version,cfg,start,end);
            } else if (kind.equals("quality")) {
                cutoff(cfg,kind);
                hash=digest("DEMO-01",id,product,snapshot,version,cfg,start,end);
            } else if (PARENTS.containsKey(kind)) {
                parent=get(PARENTS.get(kind)+parts[1],cfg.get("upstream").asString());
                valid&=parent.valid && parent.product==product;
                hash=digest(hash,parent.hash);
                if (kind.equals("audit") || kind.equals("comparison")) {
                    cutoff(cfg,kind);
                    hash=digest("DEMO-01",id,product,snapshot,cfg,start,end,parent.hash);
                }
                if (kind.equals("attainment") || kind.equals("ledger") || kind.equals("cleaning") || kind.equals("linkage")) valid&=cfg.path("unit").equals(parent.config.path("unit"))
                    && OffsetDateTime.parse(cfg.path("cutoff").asString()).isEqual(OffsetDateTime.parse(parent.config.path("cutoff").asString()));
                if (kind.equals("independent")) valid&=cfg.path("unit").equals(parent.config.path("base_unit"));
                if (kind.equals("orders")) valid&="订单".equals(parent.config.path("types").path("ORDER").asString(""))
                    && cfg.path("unit").equals(parent.config.path("base_unit"));
                if (kind.equals("demand")) valid&="DP-02-004".equals(parent.config.path("producer").asString(""));
                if (kind.equals("customer")) valid&=parent.config.path("leaves").has(cfg.path("channel").asString());
            }
            var result=new PlanningSource(id,product,version,snapshot,cfg,valid,hash,parent);
            cache.put(key,result);
            return result;
        }
    }
}

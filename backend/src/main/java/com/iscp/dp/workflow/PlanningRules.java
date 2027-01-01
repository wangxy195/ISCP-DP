package com.iscp.dp.workflow;

import java.math.*;
import java.time.*;
import java.util.*;
import java.util.function.*;
import org.springframework.jdbc.core.JdbcTemplate;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.*;

/** One evaluator per batch. Input nodes are immutable, results retain physical CSV row numbers. */
public abstract class PlanningRules {
    protected static final JsonMapper JSON=JsonMapper.builder().build();
    protected PlanningSource source;
    protected ObjectNode cfg;
    protected JdbcTemplate db;
    protected String scope,region,feature;
    protected final List<ObjectNode> rows=new ArrayList<>();
    protected final ObjectNode report=JSON.createObjectNode();
    protected boolean preview;
    protected JsonNode prior;
    protected ArrayNode inputs;

    final ObjectNode evaluate(JdbcTemplate db,String feature,String scope,String region,PlanningSource source,
                              ArrayNode inputs,boolean preview,JsonNode prior) {
        this.db=db;
        this.scope=scope;
        this.region=region;
        this.feature=feature;
        this.source=source;
        this.cfg=source.config();
        this.preview=preview;
        this.prior=prior;
        this.inputs=inputs;
        prepare();
        var seen=new HashSet<JsonNode>();
        for (int i=0;i<this.inputs.size();i++) {
            var raw=(ObjectNode)this.inputs.get(i);
            if (deduplicate(raw) && !seen.add(raw)) continue;
            var row=obj("raw",raw,"row",i+2,"source_ref",raw.get("source_ref"),"day",raw.get("business_date"),
                "source_id",source.id(),"source_hash",source.hash(),"rule_set","DEMO-01","rule","R03",
                "code","","field","","reason","");
            rows.add(row);
            try { resolve(row,raw); }
            catch (Rejected ex) { reject(row,ex.code,ex.field,ex.reason); }
        }
        finish();
        int count=rows.size(),bad=(int)rows.stream().filter(r->has(r,"code")).count();
        set(report,"rows",rows,"checked",count,"passed",count-bad,"errors",bad,"duplicates",duplicates(),
            "source_hash",source.hash(),"rule_set","DEMO-01","rate",count==0?null:Math.rint(10000.0*(count-bad)/count)/100);
        return report;
    }

    protected int duplicates() { return inputs.size()-rows.size(); }
    protected boolean deduplicate(ObjectNode raw) { return has(raw,"source_ref"); }
    protected void prepare() {}
    protected abstract void resolve(ObjectNode row,ObjectNode raw);
    protected abstract void finish();
    protected void observe(UUID id) {}

    protected static class Rejected extends RuntimeException {
        final String code,field,reason;
        public Rejected(String code,String field,String reason) {
            super(reason,null,false,false);
            this.code=code;
            this.field=field;
            this.reason=reason;
        }
    }

    protected static void check(boolean ok,String code,String field,String reason) {
        if (!ok) throw new Rejected(code,field,reason);
    }

    protected void reject(ObjectNode r,String code,String field,String reason) {
        set(r,"error_id",feature+"."+code,"code",code,"field",field,"reason",reason,"result_value","未核实");
    }

    protected static ObjectNode obj(Object... fields) { return set(JSON.createObjectNode(),fields); }
    protected static ObjectNode set(ObjectNode r,Object... fields) {
        for (int i=0;i<fields.length;i+=2) {
            Object value=fields[i+1];
            r.set((String)fields[i],value instanceof JsonNode node?node:JSON.valueToTree(value));
        }
        return r;
    }
    protected static String str(JsonNode row,String key) { return row.path(key).asString(""); }
    protected static String at(JsonNode row,int index) { return row.path(index).asString(""); }
    protected static boolean has(JsonNode row,String key) {
        var value=row.path(key);
        if (value.isContainer()) return !value.isEmpty();
        if (value.isNumber()) return value.asDouble()!=0;
        return value.isBoolean()?value.asBoolean():!str(row,key).isEmpty();
    }
    protected static void copy(ObjectNode row,JsonNode raw,String fields) {
        for (String k:fields.split(" ")) row.set(k,raw.get(k));
    }
    protected static void normalize(ObjectNode r,JsonNode raw,String fields,String... values) {
        int index=0;
        for (String field:fields.split(" ")) {
            String value=str(raw,field);
            r.put(field,value.equals("DEMO"+(index+1))?values[index]:value);
            index++;
        }
    }
    protected static boolean contains(JsonNode items,String value) {
        return items.isObject()?items.has(value):items.valueStream().anyMatch(v->value.equals(v.asString("")));
    }
    protected static void required(JsonNode raw,String names,String reason) {
        for (String k:names.split(" ")) check(has(raw,k),"E102",k,reason);
    }
    protected static boolean date(String day) {
        try { return LocalDate.parse(day).toString().equals(day); }
        catch (DateTimeException ex) { return false; }
    }
    protected static boolean between(String day,String start,String end) {
        return start.compareTo(day)<=0 && day.compareTo(end)<0;
    }
    protected static List<JsonNode> effective(JsonNode spans,String day) {
        return spans.valueStream().filter(v->between(day,at(v,0),at(v,1))).toList();
    }
    protected static List<JsonNode> permits(JsonNode cfg,String sku,String channel,String day) {
        var hits=cfg.path("permits").valueStream().filter(p->channel.equals(str(p,"channel"))
            && (sku.equals(str(p,"sku")) || "*".equals(str(p,"sku"))) && between(day,str(p,"start"),str(p,"end"))).toList();
        var exact=hits.stream().filter(p->sku.equals(str(p,"sku"))).toList();
        return exact.isEmpty()?hits:exact;
    }
    protected static String number(BigDecimal value) { return value.stripTrailingZeros().toPlainString(); }
    protected static List<String> key(JsonNode r,String fields) { return PlanningReportController.key(r,fields); }
    protected void sort(String names) {
        Comparator<ObjectNode> order=(a,b)->0;
        for (String name:names.split(" ")) order=order.thenComparing(r->str(r,name));
        rows.sort(order.thenComparingInt(r->r.get("row").asInt()));
    }
    protected List<List<ObjectNode>> groups(String fields,Predicate<ObjectNode> include) {
        var groups=new LinkedHashMap<List<String>,List<ObjectNode>>();
        for (var r:rows) if (include.test(r)) groups.computeIfAbsent(key(r,fields),k->new ArrayList<>()).add(r);
        return new ArrayList<>(groups.values());
    }
    protected void conflict(List<ObjectNode> group,String field,String message) {
        if (group.size()<2) return;
        var ids=group.stream().limit(10).map(r->r.get("row")).toList();
        for (var r:group) {
            set(r,"conflict",ids,"conflict_count",group.size());
            reject(r,"E103",field,message);
        }
    }
    protected void conflicts(String fields,Predicate<ObjectNode> include,String field,String message) {
        for (var group:groups(fields,include)) conflict(group,field,message);
    }
    protected void refs(String message) { conflicts("source_ref",r->has(r,"source_ref"),"source_ref",message); }

    protected void requiredAll(JsonNode raw,String reason) {
        for (String k:raw.propertyNames()) check(has(raw,k),"E102",k,reason);
    }
    protected static List<JsonNode> active(JsonNode periods,String day) {
        return periods.valueStream().filter(p->between(day,str(p,"start"),str(p,"end"))).toList();
    }
    protected static boolean workday(JsonNode location,LocalDate day) {
        return contains(location.path("extra"),day.toString()) ||
            (day.getDayOfWeek().getValue()<=5 && !contains(location.path("off"),day.toString()));
    }
    protected static OffsetDateTime timestamp(String time) {
        if (!time.matches("[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}(:[0-9]{2}([.][0-9]{1,6})?)?(Z|[+-][0-9]{2}:[0-9]{2})"))
            throw new DateTimeException("Invalid timestamp");
        return OffsetDateTime.parse(time);
    }
    protected static String iso(OffsetDateTime time) {
        return time.format(java.time.format.DateTimeFormatter.ofPattern(
            time.getNano()==0?"uuuu-MM-dd'T'HH:mm:ssxxx":"uuuu-MM-dd'T'HH:mm:ss.SSSSSSxxx"));
    }
    protected void impact(String fields,String compare) {
        var old=new HashMap<List<String>,JsonNode>();
        for (var r:prior) old.put(key(r,fields),r);
        var affected=new TreeSet<List<String>>(Comparator.comparing((List<String> k)->k.get(0)).thenComparing(k->k.get(1)));
        for (var r:rows) if (!has(r,"code")) {
            var p=old.remove(key(r,fields));
            if (p!=null && Arrays.stream(compare.split(" ")).allMatch(k->Objects.equals(r.get(k),p.get(k)))) continue;
            if (p!=null) affected.add(key(p,"unit batch"));
            affected.add(key(r,"unit batch"));
        }
        for (var p:old.values()) affected.add(key(p,"unit batch"));
        set(report,"impact",affected.stream().map(k->obj("unit",k.get(0),"batch",k.get(1))).toList());
    }

    protected static void validateQuantity(JsonNode raw,String field) {
        check(!has(raw,field)||str(raw,field).matches("-?[0-9]{1,16}([.][0-9]{1,8})?"),
            "E109",field,"数量最多 16 位整数和 8 位小数");
    }
    protected void traceConflicts(String fields,String field,String reason) {
        refs(reason);
        conflicts(fields,r->has(r,"source_ref") && key(r,fields).stream().noneMatch(String::isEmpty),field,reason);
        for(var r:rows) r.remove("conflict_count");
    }
}

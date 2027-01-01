package com.iscp.dp.dp01.dp01001.imports;

import com.iscp.dp.dp01.dp01001.mapping.Dp01001MappingRules;
import java.nio.charset.CharacterCodingException;
import java.time.*;
import java.time.temporal.ChronoUnit;
import java.util.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.*;

public class Dp01001Preflight {
    private static final JsonMapper JSON=JsonMapper.builder().build();
    private static final List<String> HEADER=List.of("sku_code","mtm_code","valid_from","valid_to","reason");
    private final JsonNode draft,catalog;
    private final String lo,hi;
    private final Map<String,List<String>> expected=new LinkedHashMap<>();
    private final Map<Integer,String> originals=new HashMap<>();
    private final List<ObjectNode> issues=new ArrayList<>();
    private final ArrayNode paths=JSON.createArrayNode(),warnings=JSON.createArrayNode(),segments=JSON.createArrayNode();
    private final Map<String,Long> metrics=new TreeMap<>(Map.of("unique",0L,"duplicate",0L,"missing",0L,"total",0L));
    private int count;

    public Dp01001Preflight(JsonNode draft) {
        this.draft=draft;
        catalog=draft.path("catalog");
        lo=draft.path("window_from").asString();
        hi=draft.path("window_to").asString();
    }

    private static ObjectNode issue(String code,String field,String advice,List<Integer> rows,
                                    String sku,String start,String end,String raw) {
        var node=JSON.createObjectNode().put("code",code).put("field",field).put("advice",advice)
            .put("sku",sku).put("start",start).put("end",end).put("raw",raw);
        node.set("rows",JSON.valueToTree(rows));
        return node;
    }

    static ObjectNode failed(String code,String field,String advice,Integer... lines) {
        var report=JSON.createObjectNode().putNull("count").put("passed",0).put("skus",0).putNull("metrics");
        for (String k:List.of("warnings","changes","paths")) report.putArray(k);
        report.putArray("issues").add(issue(code,field,advice,List.of(lines),"","","",""));
        return report;
    }

    private static String max(String a,String b) { return a.compareTo(b)>=0?a:b; }
    private static String min(String a,String b) { return a.compareTo(b)<=0?a:b; }

    private void inventory() {
        for (var id:catalog.path("required_skus")) {
            String sku=id.asString();
            var span=catalog.path("skus").path(sku);
            if (span.isMissingNode()) {
                issues.add(issue("E101","source","修复来源清单",List.of(),sku,"","",""));
                continue;
            }
            String start=max(lo,span.get(0).asString()),end=min(hi,span.get(1).asString());
            if (start.compareTo(end)<0) expected.put(sku,List.of(start,end));
        }
        if (expected.isEmpty()) issues.add(issue("E104","source","缺少应覆盖清单，请核实来源",List.of(),"","","",""));
        var same=new LinkedHashMap<String,List<String>>();
        for (String sku:expected.keySet()) {
            var attrs=catalog.path("attributes").path(sku);
            var color=attrs.path("color");
            var memory=attrs.path("memory_gb");
            var storage=attrs.path("storage_gb");
            if (!color.isString() || color.asString().isBlank() || !memory.isIntegralNumber() || memory.asInt()<1
                    || !storage.isIntegralNumber() || storage.asInt()<1) {
                issues.add(issue("E105","attributes","请核对来源颜色、内存和存储（GB）",List.of(),sku,"","",""));
                continue;
            }
            String profile=color.asString()+" / "+memory.asInt()+" GB / "+storage.asInt()+" GB";
            same.computeIfAbsent(profile,k->new ArrayList<>()).add(sku);
        }
        same.forEach((profile,skus)->{
            if (skus.size()>1) warnings.add(JSON.valueToTree(Map.of("code","W201","profile",profile,
                "skus",skus.stream().sorted().toList())));
        });
    }

    private void line(int n,List<String> cols) {
        String raw=String.join(",",cols).replace('\0','�');
        originals.put(n,raw);
        String sku=cols.isEmpty()?"":cols.getFirst().strip().replace('\0','�');
        String key=sku.substring(0,Math.min(sku.length(),64));
        if (cols.size()!=5 || cols.stream().anyMatch(s->s.indexOf(0)>=0)) {
            issues.add(issue("FORMAT","row","检查列数和非法字符",List.of(n),key,"","",raw));
            return;
        }
        String mtm=cols.get(1).strip(),a=cols.get(2).strip(),b=cols.get(3).strip(),reason=cols.get(4).strip();
        var parent=catalog.path("parents").path(mtm);
        boolean eligible=false;
        for (var id:catalog.path("eligible").path(sku)) if (id.asString().equals(mtm)) eligible=true;
        var range=expected.get(sku);
        if (sku.isEmpty() || mtm.isEmpty() || sku.length()>64 || mtm.length()>64)
            issues.add(issue("E101","sku_code/mtm_code","补齐来源编码，最多 64 字符",List.of(n),key,"","",raw));
        else if (reason.isEmpty() || reason.length()>300)
            issues.add(issue("FORMAT","reason","提供 1–300 字的变更依据",List.of(n),sku,"","",raw));
        else if (!validDate(a) || !validDate(b) || lo.compareTo(a)>0 || a.compareTo(b)>=0 || hi.compareTo(b)<0)
            issues.add(issue("E102","valid_from/valid_to","检查日期格式、先后及版本窗口",List.of(n),sku,"","",raw));
        else if (!catalog.path("skus").has(sku))
            issues.add(issue("E101","sku_code","修复来源 SKU",List.of(n),sku,a,b,raw));
        else if (range==null || range.get(0).compareTo(a)>0 || range.get(1).compareTo(b)<0)
            issues.add(issue("E104","sku_code","移除计划范围外覆盖",List.of(n),sku,a,b,raw));
        else if (parent.path("model_code").asString("").isEmpty() || parent.path("family").asString("").isEmpty()
                || parent.path("start").asString().compareTo(a)>0 || parent.path("end").asString().compareTo(b)<0 || !eligible) {
            String end=parent.path("end").asString("");
            issues.add(issue("E101","mtm_code","核对 MTM、来源资格和父链有效期",List.of(n),sku,
                end.compareTo(b)<0?max(a,end):a,b,raw));
        } else paths.addObject().put("sku",sku).put("mtm",mtm).put("valid_from",a).put("valid_to",b)
            .put("reason",reason).put("source_row",n).put("path_id",sku+"@"+a);
    }

    private boolean validDate(String input) {
        try {
            return input.length()==10 && LocalDate.parse(input).toString().equals(input);
        } catch (DateTimeException ex) { return false; }
    }

    private boolean intervals() {
        var events=new HashMap<String,TreeMap<String,List<Integer>>>();
        for (var p:paths) {
            var points=events.computeIfAbsent(p.get("sku").asString(),k->new TreeMap<>());
            int n=p.get("source_row").asInt();
            points.computeIfAbsent(p.get("valid_from").asString(),k->new ArrayList<>()).add(n);
            points.computeIfAbsent(p.get("valid_to").asString(),k->new ArrayList<>()).add(-n);
        }
        long conflictBytes=0;
        for (String sku:expected.keySet()) {
            var points=events.getOrDefault(sku,new TreeMap<>());
            for (String bound:expected.get(sku)) points.putIfAbsent(bound,List.of());
            var active=new TreeSet<Integer>();
            for (String start:points.keySet()) {
                String end=points.higherKey(start);
                if (end==null) break;
                for (int n:points.get(start)) {
                    if (n>0) active.add(n);
                    else active.remove(-n);
                }
                long days=ChronoUnit.DAYS.between(LocalDate.parse(start),LocalDate.parse(end));
                segments.addArray().add(sku).add(start).add(end).add(active.size());
                metrics.merge("total",days,Long::sum);
                metrics.merge(active.isEmpty()?"missing":active.size()==1?"unique":"duplicate",days,Long::sum);
                if (active.isEmpty())
                    issues.add(issue("E104","valid_from/valid_to","补齐缺失区间",List.of(),sku,start,end,""));
                if (active.size()>1) {
                    for (int n:active) conflictBytes+=originals.get(n).length();
                    if (conflictBytes>16*1024*1024) return false;
                    issues.add(issue("E103","valid_from/valid_to","调整重叠边界，止日不计入",List.copyOf(active),
                        sku,start,end,String.join("\n",active.stream().map(originals::get).toList())));
                }
            }
        }
        return true;
    }

    private Map<String,JsonNode> index(JsonNode items) {
        var entries=new TreeMap<String,JsonNode>();
        for (var p:items) entries.put(p.path("sku").asString()+"\0"+p.path("valid_from").asString(),p);
        return entries;
    }

    public ObjectNode check(byte[] raw) {
        inventory();
        try {
            var reader=new Dp01001CsvReader(raw);
            if (!HEADER.equals(reader.next())) return failed("FORMAT","header","使用固定五列 UTF-8 CSV 模板",1);
            while (true) {
                int n=reader.line;
                var values=reader.next();
                if (values==null) break;
                if (++count>50000) return failed("LIMIT","file","超过 50,000 行，禁止截断入版",n);
                line(n,values);
            }
        } catch (CharacterCodingException | IllegalArgumentException ex) {
            return failed("FORMAT","file","检查 UTF-8 编码、引号和字段长度");
        }
        try {
            Dp01001MappingRules.validate((ArrayNode)draft.get("substitutions"),catalog.get("skus"));
        } catch (Dp01001MappingRules.Rejection ex) {
            issues.add(issue((String)ex.detail.get("code"),"substitutions","请先修复独立替代关系",List.of(),"","","",""));
        }
        if (!intervals()) return failed("LIMIT","file","冲突明细过多，请先清理大批重叠记录再预检");
        issues.sort(Comparator.comparingInt((ObjectNode x)->x.path("rows").path(0).asInt(50002))
            .thenComparing(x->x.get("field").asString()).thenComparing(x->x.get("code").asString()));
        var blocked=new HashSet<Integer>();
        for (var issue:issues) for (var row:issue.path("rows")) blocked.add(row.asInt());
        var before=index(draft.path("paths"));
        var after=index(paths);
        var keys=new TreeSet<>(before.keySet());
        keys.addAll(after.keySet());
        var result=JSON.createObjectNode().put("count",count).put("passed",count-blocked.size())
            .put("skus",paths.valueStream().map(p->p.get("sku")).distinct().count());
        var changes=result.putArray("changes");
        for (String k:keys) {
            var a=before.get(k);
            var b=after.get(k);
            if (a!=null && b!=null && List.of("mtm","valid_to","reason").stream()
                    .allMatch(field->Objects.equals(a.get(field),b.get(field)))) continue;
            var row=changes.addObject().put("kind",a==null?"新增":b==null?"删除":"修改");
            row.set("before",a);
            row.set("after",b);
        }
        result.set("metrics",JSON.valueToTree(metrics));
        result.set("segments",segments);
        result.set("issues",JSON.valueToTree(issues));
        result.set("warnings",warnings);
        result.set("paths",issues.isEmpty()?paths:JSON.createArrayNode());
        return result;
    }
}

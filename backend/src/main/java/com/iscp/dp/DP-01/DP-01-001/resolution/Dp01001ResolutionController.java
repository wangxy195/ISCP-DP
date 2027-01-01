package com.iscp.dp.dp01.dp01001.resolution;

import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.*;
import org.springframework.http.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import tools.jackson.databind.json.JsonMapper;

@RestController
@Transactional
@RequestMapping("/api/dp/v1")
public class Dp01001ResolutionController {
    private final JdbcTemplate db;
    private final JsonMapper json;
    private static final Set<String> HEADER = Set.of("scope_code","version_code","batch","rows");
    private static final Set<String> LINE = Set.of("row","sku_code","product_level","product_code","as_of","end_exclusive");

    public Dp01001ResolutionController(JdbcTemplate db, JsonMapper json) {
        this.db = db;
        this.json = json;
    }

    record Input(int row, String sku_code, String product_level, String product_code,
                 LocalDate as_of, LocalDate end_exclusive) {}
    record Path(String sku, String family, String model, String mtm, LocalDate start, LocalDate end) {}
    record Version(long id, LocalDate start, LocalDate end, String snapshot) {}

    private static String code(Object value, boolean optional) {
        if (optional && value == null) return null;
        if (!(value instanceof String s) || s.isBlank() || s.strip().length() > 64)
            throw new IllegalArgumentException();
        return s.strip();
    }

    private static Input parse(Object raw) {
        if (!(raw instanceof Map<?,?> m) || !LINE.containsAll(m.keySet())
                || !(m.get("row") instanceof Integer n) || n < 1) throw new IllegalArgumentException();
        String end = code(m.get("end_exclusive"),true);
        return new Input(n,code(m.get("sku_code"),true),
            m.containsKey("product_level") ? code(m.get("product_level"),false) : "SKU",
            code(m.get("product_code"),true),LocalDate.parse(code(m.get("as_of"),false)),
            end == null ? null : LocalDate.parse(end));
    }

    private static Map<String,Object> failure(Input item, String reason) {
        return Map.of("row",item.row,"status","ERROR","code",reason);
    }

    static Map<String,Object> evaluate(Input item, Version version, List<Path> paths) {
        LocalDate start = item.as_of;
        if (start.isBefore(version.start) || !start.isBefore(version.end)) return failure(item,"E102");
        LocalDate end = item.end_exclusive == null ? start.plusDays(1) : item.end_exclusive;
        if (!end.isAfter(start) || end.isAfter(version.end)) return failure(item,"E102");
        if (!item.product_level.equals("SKU") || item.sku_code == null ||
            (item.product_code != null && !item.product_code.equals(item.sku_code))) return failure(item,"E112");

        LocalDate cursor = start;
        List<Path> hits = new ArrayList<>();
        for (Path path : paths) {
            LocalDate a = path.start.isBefore(start) ? start : path.start;
            LocalDate b = path.end.isAfter(end) ? end : path.end;
            if (!a.isBefore(b)) continue;
            if (!a.equals(cursor)) return failure(item,a.isBefore(cursor) ? "E103" : "E112");
            hits.add(path);
            cursor = b;
        }
        if (!cursor.equals(end)) return failure(item,"E112");
        if (hits.size() > 1) return Map.of("row",item.row,"status","ERROR","code","E111",
            "split_dates",hits.stream().skip(1).map(Path::start).toList());
        Path hit = hits.getFirst();
        return Map.of("row",item.row,"status","OK","sku_code",hit.sku,"family_code",hit.family,
            "model_code",hit.model,"mtm_code",hit.mtm,"path_ref",version.id+"/"+hit.sku+"/"+hit.start);
    }

    private ResponseEntity<?> error(int status, String detail) {
        return ResponseEntity.status(status).body(Map.of("detail",detail.equals("E108") ? detail : Map.of("code",detail)));
    }

    private ResponseEntity<?> authorize(String scope, String actor, boolean publish) {
        if (actor == null || !actor.matches("[a-z0-9]{1,32}")) return error(422,"E102");
        var grants = db.queryForList("""
            SELECT role,full_scope FROM dp.grant_scope
            WHERE tenant='T-DEMO' AND bu='MBG' AND model=? AND actor=?
            """,scope,actor);
        if (grants.isEmpty()) return ResponseEntity.status(404).body(Map.of("detail","Not found"));
        return grants.stream().anyMatch(g -> Boolean.TRUE.equals(g.get("full_scope"))
            && (!publish || "publisher".equals(g.get("role")))) ? null : error(403,"E108");
    }

    @PostMapping("/resolve")
    public ResponseEntity<?> resolve(@RequestBody Map<String,Object> body,
            @RequestHeader(value="X-Demo-Actor",required=false) String actor,
            @RequestHeader(value="X-Request-ID",required=false) UUID request) {
        UUID id = request == null ? UUID.randomUUID() : request;
        if (!HEADER.containsAll(body.keySet()) || !(body.get("rows") instanceof List<?> rows)
                || rows.isEmpty() || rows.size()>1000) return error(422,"E102");
        String scope, versionCode, batch;
        List<Input> items;
        try {
            scope = code(body.get("scope_code"),false);
            versionCode = code(body.get("version_code"),false);
            batch = code(body.get("batch"),true);
            items = rows.stream().map(Dp01001ResolutionController::parse).toList();
        } catch (IllegalArgumentException | DateTimeParseException ex) {
            return error(422,"E102");
        }
        var denied = authorize(scope,actor,false);
        if (denied != null) return denied;
        var versions = db.query("""
            SELECT id,window_from,window_to,snapshot_id FROM dp.product_version
            WHERE tenant='T-DEMO' AND bu='MBG' AND model=? AND version_code=?
            """,(rs,i) -> new Version(rs.getLong(1),rs.getObject(2,LocalDate.class),
                rs.getObject(3,LocalDate.class),rs.getString(4)),scope,versionCode);
        if (versions.isEmpty()) return ResponseEntity.status(404).body(Map.of("detail","Not found"));
        if (items.stream().map(Input::row).distinct().count()!=items.size()) return error(409,"E109");
        Version version = versions.getFirst();
        Map<String,List<Path>> paths = new HashMap<>();
        String[] skus = items.stream().map(Input::sku_code).filter(Objects::nonNull).distinct().toArray(String[]::new);
        db.query("""
            SELECT sku,family,model_code,mtm,valid_from,valid_to FROM dp.product_path
            WHERE version_id=? AND in_scope AND sku=ANY(?) ORDER BY sku,valid_from
            """,ps -> {
                ps.setLong(1,version.id);
                ps.setArray(2,ps.getConnection().createArrayOf("text",skus));
            },rs -> {
                String sku = rs.getString(1);
                paths.computeIfAbsent(sku,k -> new ArrayList<>()).add(new Path(sku,rs.getString(2),
                    rs.getString(3),rs.getString(4),rs.getObject(5,LocalDate.class),rs.getObject(6,LocalDate.class)));
            });
        var results = items.stream().map(i -> evaluate(i,version,paths.getOrDefault(i.sku_code,List.of()))).toList();
        long ok = results.stream().filter(r -> "OK".equals(r.get("status"))).count();
        Map<String,Object> inputs = new LinkedHashMap<>(Map.of("scope_code",scope,"version_code",versionCode,"rows",items));
        inputs.put("batch",batch);
        Map<String,Object> result = new LinkedHashMap<>(Map.of("request_id",id,"version_code",versionCode,
            "snapshot_id",version.snapshot,"rows",results,"ok",ok,"failed",items.size()-ok,"deliverable",ok==items.size()));
        result.put("batch",batch);
        String encoded = json.writeValueAsString(inputs);
        int inserted = db.update("""
            INSERT INTO dp.audit(request_id,actor,model,action,result)
            VALUES(?,?,?,'DP-01-001.resolve',?) ON CONFLICT DO NOTHING
            """,id,actor,scope,ok>0?"200":"422");
        if (inserted==1) {
            db.update("""
                INSERT INTO dp.resolution(request_id,version_id,actor,batch,inputs,result)
                VALUES(?,?,?,?,?::jsonb,?::jsonb)
                """,id,version.id,actor,batch,encoded,json.writeValueAsString(result));
        } else {
            var saved = db.queryForList("""
                SELECT result::text FROM dp.resolution WHERE request_id=? AND actor=? AND inputs=?::jsonb
                """,String.class,id,actor,encoded);
            if (saved.isEmpty()) return error(409,"E109");
            var prior = json.readTree(saved.getFirst());
            return reply(id,prior.path("ok").asInt(),prior);
        }
        return reply(id,ok,result);
    }

    private ResponseEntity<?> reply(UUID id,long ok,Object result) {
        return ResponseEntity.status(ok>0 ? 200 : 422).cacheControl(CacheControl.noStore())
            .header("X-Request-ID",id.toString()).body(result);
    }

    @PostMapping("/demo/resolutions/{id}/deliver")
    public ResponseEntity<?> deliver(@PathVariable UUID id, @RequestParam("scope_code") String scope,
            @RequestHeader(value="X-Demo-Actor",required=false) String actor) {
        scope = scope.strip();
        if (scope.isEmpty() || scope.length()>64) return error(422,"E102");
        var denied = authorize(scope,actor,true);
        if (denied != null) return denied;
        var saved = db.queryForList("""
            SELECT r.batch, r.result->>'deliverable'='true' AND r.result->>'failed'='0' AS ready
            FROM dp.resolution r JOIN dp.product_version v ON v.id=r.version_id
            WHERE r.request_id=? AND v.model=? AND v.tenant='T-DEMO' AND v.bu='MBG'
            """,id,scope);
        if (saved.isEmpty()) return ResponseEntity.status(404).body(Map.of("detail","Not found"));
        Object batch = saved.getFirst().get("batch");
        if (batch==null || !Boolean.TRUE.equals(saved.getFirst().get("ready"))) return error(422,"E112");
        db.update("INSERT INTO dp.plan_receipt(model,batch,request_id) VALUES(?,?,?) ON CONFLICT DO NOTHING",
            scope,batch,id);
        var receipt = db.queryForMap("SELECT * FROM dp.plan_receipt WHERE model=? AND batch=?",scope,batch);
        return id.equals(receipt.get("request_id")) ? ResponseEntity.ok(receipt) : error(409,"E109");
    }
}

package com.iscp.dp.dp01.dp01001.report;

import java.nio.charset.StandardCharsets;
import java.security.*;
import java.util.*;
import org.springframework.http.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

@RestController
@Transactional
@RequestMapping("/api/dp/v1/exports")
public class Dp01001ExportController extends Dp01001ReportSupport {
    private static final Map<String,String> COLUMNS=Map.of(
        "quality","report sku start end code group rows field advice",
        "movement","sample id part sku day before after qty unit status",
        "delivery","event_id generation target sent_at acked_at attempts status ack_ref last_error");

    public Dp01001ExportController(JdbcTemplate db,JsonMapper json) {
        super(db,json);
    }

    private List<String> permit(JsonNode report,String actor) {
        String kind=report.path("kind").asString();
        if (!COLUMNS.containsKey(kind)) throw new Fault(403,"E108");
        var grant=access(report.path("model").asString(),actor);
        boolean quantity=report.path("needs_quantity").asBoolean();
        if ((report.path("needs_file").asBoolean() && !grant.editor()) || (quantity && !grant.quantity()))
            throw new Fault(403,"E108");
        return Arrays.stream(COLUMNS.get(kind).split(" ")).filter(k->quantity || !k.equals("qty")).toList();
    }

    private static String cell(String value) {
        String stripped=value.stripLeading();
        boolean protect=(!stripped.isEmpty() && "=+-@".indexOf(stripped.charAt(0))>=0)
            || (!value.isEmpty() && "\t\r\n".indexOf(value.charAt(0))>=0);
        return "\""+(protect?"'":"")+value.replace("\"","\"\"")+"\"";
    }

    private byte[] render(JsonNode rows,List<String> fields) {
        StringBuilder csv=new StringBuilder("\ufeff");
        csv.append(String.join(",",fields.stream().map(Dp01001ExportController::cell).toList())).append("\r\n");
        for (var row:rows) {
            var cells=new StringJoiner(",");
            for (String key:fields) {
                var value=row.path(key);
                cells.add(cell(value.isArray()?value.toString().replace(",",", "):value.asString("")));
            }
            csv.append(cells).append("\r\n");
        }
        return csv.toString().getBytes(StandardCharsets.UTF_8);
    }

    private static String checksum(byte[] csv) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(csv));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    private static Map<String,Object> status(UUID id,Object expires,String checksum,JsonNode report) {
        return Map.of("id",id,"status","ready","expires_at",expires,"checksum",checksum,
            "count",report.path("rows").size(),"filters",report.path("filters"));
    }

    record Export(UUID report_id,List<String> fields,String format) {}

    @PostMapping
    @ResponseStatus(HttpStatus.ACCEPTED)
    public Object create(@RequestHeader("X-Demo-Actor") String actor,@RequestBody Export input) {
        if (input.report_id==null || (input.format!=null && !input.format.equals("csv"))) throw new Fault(422,"Invalid export");
        var report=json.readTree(one(db.queryForList("""
            SELECT to_jsonb(r)::text FROM dp.report_snapshot r WHERE r.id=? AND actor=?
            """,String.class,input.report_id,actor)));
        var allowed=permit(report,actor);
        var fields=input.fields==null?allowed:input.fields;
        if (fields.isEmpty() || !allowed.containsAll(fields)) throw new Fault(403,"E108");
        var checksum=checksum(render(report.path("rows"),fields));
        var id=UUID.randomUUID();
        var expires=db.queryForObject("""
            INSERT INTO dp.report_export(id,report_id,fields,checksum)
            VALUES(?,?,?::jsonb,?) RETURNING expires_at
            """,java.time.OffsetDateTime.class,id,input.report_id,json.writeValueAsString(fields),checksum);
        return status(id,expires,checksum,report);
    }

    @GetMapping("/{id}")
    public ResponseEntity<?> status(@PathVariable UUID id,@RequestHeader("X-Demo-Actor") String actor) {
        return fetch(id,actor,false);
    }

    @GetMapping("/{id}/download")
    public ResponseEntity<?> download(@PathVariable UUID id,@RequestHeader("X-Demo-Actor") String actor) {
        return fetch(id,actor,true);
    }

    private ResponseEntity<?> fetch(UUID id,String actor,boolean download) {
        if (!actor.matches("[a-z0-9]{1,32}")) throw new Fault(422,"Invalid actor");
        var report=json.readTree(one(db.queryForList("""
            SELECT to_jsonb(t)::text FROM (
                SELECT r.*,x.fields,x.checksum,x.expires_at,x.expires_at>clock_timestamp() AS valid
                FROM dp.report_export x JOIN dp.report_snapshot r ON r.id=x.report_id WHERE x.id=?
            ) t
            """,String.class,id)));
        boolean allowed=actor.equals(report.path("actor").asString()) && report.path("valid").asBoolean();
        var fields=new ArrayList<String>();
        for (var field:report.path("fields")) fields.add(field.asString());
        try {
            allowed=allowed && permit(report,actor).containsAll(fields);
        } catch (Fault ex) {
            allowed=false;
        }
        db.update("INSERT INTO dp.audit(request_id,actor,model,action,result) VALUES(?,?,?,?,?)",
            UUID.randomUUID(),actor,report.path("model").asString(),"DP-01-001.export."+id,allowed?"200":"403");
        if (!allowed) return ResponseEntity.status(403).body(Map.of("detail","E108"));
        if (!download) return ResponseEntity.ok(status(id,report.get("expires_at"),report.path("checksum").asString(),report));
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).contentType(MediaType.parseMediaType("text/csv"))
            .header("Content-Disposition","attachment; filename=\""+id+".csv\"").body(render(report.path("rows"),fields));
    }
}

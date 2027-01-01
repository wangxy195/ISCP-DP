package com.iscp.dp.dp01.dp01001.imports;

import com.iscp.dp.dp01.dp01001.mapping.Dp01001MappingRules;
import jakarta.servlet.http.HttpServletRequest;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.*;
import static com.iscp.dp.dp01.dp01001.imports.Dp01001Digest.*;

@RestController
@Transactional
@RequestMapping("/api/dp/v1")
public class Dp01001ImportController {
    private static final int LIMIT=10*1024*1024;
    private final JdbcTemplate db;
    private final JsonMapper json;
    private final String actor;

    public Dp01001ImportController(JdbcTemplate db,JsonMapper json,@Value("${DP_PRODUCT_READER:editor}") String actor) {
        this.db=db;
        this.json=json;
        this.actor=actor;
    }

    static class Failure extends RuntimeException {
        final int status;
        final Object detail;
        Failure(int status,Object detail) {
            this.status=status;
            this.detail=detail;
        }
    }

    @ExceptionHandler(Failure.class)
    public ResponseEntity<?> reject(Failure error) {
        return ResponseEntity.status(error.status).body(Map.of("detail",error.detail));
    }

    private static Failure conflict(String code) {
        return new Failure(409,Map.of("code",code));
    }

    private static <T> T first(List<T> rows) {
        if (rows.isEmpty()) throw new Failure(404,"Not Found");
        return rows.getFirst();
    }

    private ObjectNode draft(long id,String user,boolean lock) {
        if (lock) first(db.queryForList("SELECT id FROM dp.mapping_draft WHERE id=? FOR UPDATE",id));
        var row=(ObjectNode)json.readTree(first(db.queryForList("""
            SELECT to_jsonb(t)::text FROM (
                SELECT d.*,v.window_from,v.window_to,v.model,v.is_current,r.paths,r.substitutions
                FROM dp.mapping_draft d JOIN dp.product_version v ON v.id=d.base_id
                JOIN dp.mapping_revision r ON (r.draft_id,r.rev)=(d.id,d.rev)
                WHERE d.id=? AND v.tenant='T-DEMO' AND v.bu='MBG'
            ) t
            """,String.class,id)));
        var roles=db.queryForList("""
            SELECT full_scope AND role='editor' FROM dp.grant_scope
            WHERE tenant='T-DEMO' AND bu='MBG' AND model=? AND actor=?
            """,Boolean.class,row.get("model").asString(),user);
        first(roles);
        if (!roles.contains(true)) throw new Failure(403,"E108");
        return row.put("source_hash",digest("P03-1",row.get("source_ref"),row.get("catalog"),
            row.get("window_from"),row.get("window_to")));
    }

    private static boolean stale(JsonNode d,long rev,String hash) {
        return d.get("rev").asLong()!=rev || !d.get("state").asString().equals("draft")
            || !d.get("is_current").asBoolean() || !d.get("source_hash").asString().equals(hash)
            || d.path("catalog").path("revoked").asBoolean(false);
    }

    private void audit(JsonNode draft,String op,UUID request) {
        db.update("INSERT INTO dp.audit(request_id,actor,model,action,result) VALUES(?,?,?,?,'200')",
            request,actor,draft.get("model").asString(),"DP-01-001."+op);
    }

    @PostMapping("/versions/{id}/imports")
    @ResponseStatus(HttpStatus.ACCEPTED)
    public Object upload(@PathVariable long id,@RequestParam("scope_id") String scope,@RequestParam String filename,
            @RequestParam String template,@RequestParam String mode,@RequestHeader("If-Match") long rev,
            @RequestHeader("Idempotency-Key") String key,HttpServletRequest request) throws IOException {
        if (!template.equals("MAP-V1") || !mode.equals("replace") || rev<1 || key.isEmpty() || key.length()>128)
            throw new Failure(422,"Invalid import parameters");
        if (!filename.toLowerCase(Locale.ROOT).endsWith(".csv") || filename.length()>255 || filename.indexOf(0)>=0
                || !"text/csv".equals(Objects.toString(request.getContentType(),"").split(";",2)[0]))
            throw new Failure(400,"UTF-8 CSV required");
        byte[] raw=request.getInputStream().readNBytes(LIMIT+1);
        if (raw.length>LIMIT) throw new Failure(413,"Request Entity Too Large");
        var d=draft(id,actor,true);
        if (!scope.strip().equals(d.get("model").asString())) throw new Failure(404,"Not Found");
        String sha=hash(raw);
        var prior=db.queryForList("""
            SELECT id,file_hash=? AND base_rev=? AND filename=? AS matches
            FROM dp.mapping_import WHERE actor=? AND draft_id=? AND idem=?
            """,sha,rev,filename,actor,id,key);
        if (!prior.isEmpty()) {
            if (!Boolean.TRUE.equals(prior.getFirst().get("matches"))) throw conflict("E109");
            return Map.of("id",prior.getFirst().get("id"));
        }
        String source=d.get("source_hash").asString();
        if (d.path("catalog").path("revoked").asBoolean(false)) throw conflict("E110");
        if (stale(d,rev,source)) throw conflict("E107");
        UUID batch=UUID.randomUUID();
        db.update("""
            INSERT INTO dp.mapping_import(id,draft_id,actor,base_rev,source_hash,filename,raw_data,file_hash,idem)
            VALUES(?,?,?,?,?,?,?,?,?)
            """,batch,id,actor,rev,source,filename,raw,sha,key);
        audit(d,"upload",batch);
        return Map.of("id",batch);
    }

    /** The row lock covers evaluation and persistence. Crashes roll back the claim. */
    @Scheduled(fixedDelay=500)
    public void preflight() {
        var rows=db.queryForList("""
            SELECT id,draft_id,actor,base_rev,source_hash,file_hash,raw_data FROM dp.mapping_import
            WHERE status='RECEIVED' OR (status='CHECKING' AND started<now()-interval '4 minutes')
            ORDER BY created_at LIMIT 1 FOR UPDATE SKIP LOCKED
            """);
        if (rows.isEmpty()) return;
        var b=rows.getFirst();
        long id=((Number)b.get("draft_id")).longValue(),rev=((Number)b.get("base_rev")).longValue();
        JsonNode report;
        try {
            var d=draft(id,(String)b.get("actor"),false);
            report=stale(d,rev,(String)b.get("source_hash"))?
                Dp01001Preflight.failed("E110","revision","草稿或来源已变化，请重新预检"):
                new Dp01001Preflight(d).check((byte[])b.get("raw_data"));
        } catch (Failure ex) {
            if (ex.status!=403 && ex.status!=404) throw ex;
            report=Dp01001Preflight.failed("E108","scope","授权已变更");
        }
        String signature=digest("P03-1",b.get("id"),b.get("file_hash"),id,rev,b.get("source_hash"),report);
        db.update("""
            UPDATE dp.mapping_import SET status=?,started=clock_timestamp(),report=?::jsonb,digest=?,
            expires_at=clock_timestamp()+interval '30 minutes' WHERE id=?
            """,report.path("issues").isEmpty()?"READY":"REJECTED",json.writeValueAsString(report),signature,b.get("id"));
    }

    private ObjectNode lookup(UUID batch,boolean lock) {
        if (lock) first(db.queryForList("SELECT id FROM dp.mapping_import WHERE id=? AND actor=? FOR UPDATE",batch,actor));
        return (ObjectNode)json.readTree(first(db.queryForList("""
            SELECT to_jsonb(t)::text FROM (
                SELECT id,draft_id,base_rev,status,octet_length(raw_data) AS bytes,filename,expires_at,report,digest,
                    receipt,file_hash,source_hash,expires_at<=clock_timestamp() AS expired
                FROM dp.mapping_import WHERE id=? AND actor=?
            ) t
            """,String.class,batch,actor)));
    }

    @GetMapping("/batches/{batch}")
    public ResponseEntity<?> read(@PathVariable UUID batch) {
        var b=lookup(batch,false);
        var d=draft(b.get("draft_id").asLong(),actor,false);
        if ("READY".equals(b.get("status").asString()) && (b.path("expired").asBoolean(false)
                || stale(d,b.get("base_rev").asLong(),b.get("source_hash").asString()))) b.put("status","EXPIRED");
        if (b.get("report") instanceof ObjectNode report) report.remove("paths");
        b.remove("expired");
        b.remove("source_hash");
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(b);
    }

    @GetMapping("/batches/{batch}/errors.csv")
    public ResponseEntity<?> errors(@PathVariable UUID batch) {
        var b=lookup(batch,false);
        var d=draft(b.get("draft_id").asLong(),actor,false);
        if (!"REJECTED".equals(b.get("status").asString()) || b.get("expired").asBoolean()) throw conflict("E110");
        audit(d,"errors."+batch,UUID.randomUUID());
        StringBuilder csv=new StringBuilder("\ufeff\"文件行\",\"字段\",\"原始值\",\"业务码\",\"SKU\",\"起日\",\"止日（不含）\",\"建议\"\r\n");
        for (var issue:b.path("report").path("issues")) {
            var numbers=new StringJoiner(",");
            for (var n:issue.get("rows")) numbers.add(n.asString());
            csv.append('"').append(numbers).append('"');
            for (String k:List.of("field","raw","code","sku","start","end","advice")) {
                String value=issue.path(k).asString("");
                String stripped=value.stripLeading();
                if ((!stripped.isEmpty() && "=+-@".indexOf(stripped.charAt(0))>=0)
                        || (!value.isEmpty() && "\t\r\n".indexOf(value.charAt(0))>=0)) value="'"+value;
                csv.append(",\"").append(value.replace("\"","\"\"")).append('"');
            }
            csv.append("\r\n");
        }
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).contentType(MediaType.parseMediaType("text/csv"))
            .header("Content-Disposition","attachment; filename=\"issues-"+batch+".csv\"")
            .body(csv.toString().getBytes(StandardCharsets.UTF_8));
    }

    @PostMapping("/versions/{id}/imports/{batch}/apply")
    public Object apply(@PathVariable long id,@PathVariable UUID batch,@RequestBody ObjectNode input,
            @RequestHeader("If-Match") long rev,@RequestHeader("Idempotency-Key") String key) {
        if (rev<1 || key.isEmpty() || key.length()>128 || !input.path("confirm").isBoolean()
                || !input.path("confirm").asBoolean() || !input.path("digest").isString()
                || !Set.of("digest","confirm","acknowledge_w201").containsAll(input.propertyNames())
                || (input.has("acknowledge_w201") && !input.get("acknowledge_w201").isBoolean()))
            throw new Failure(422,"Explicit confirmation required");
        boolean ack=input.path("acknowledge_w201").asBoolean(false);
        String supplied=input.get("digest").asString().strip();
        var b=lookup(batch,true);
        if (b.get("draft_id").asLong()!=id) throw new Failure(404,"Not Found");
        var d=draft(id,actor,true);
        var payload=json.writeValueAsString(Map.of("batch",batch,"rev",rev,"digest",supplied,"acknowledge_w201",ack));
        if (db.queryForObject("""
            SELECT EXISTS(SELECT 1 FROM dp.mapping_revision WHERE draft_id=? AND actor=? AND action='import'
                AND idem=? AND payload<>?::jsonb)
            """,Boolean.class,id,actor,key,payload)) throw conflict("E109");
        var report=b.path("report");
        boolean warning=!report.path("warnings").isEmpty() && !ack;
        boolean matches=supplied.equals(b.path("digest").asString(""));
        if (b.get("status").asString().equals("APPLIED")) {
            if (!matches || rev!=b.get("base_rev").asLong() || warning) throw conflict("E109");
            return b.get("receipt");
        }
        if (b.get("base_rev").asLong()!=rev || d.get("rev").asLong()!=rev) throw conflict("E107");
        String source=b.get("source_hash").asString();
        if (!b.get("status").asString().equals("READY") || b.get("expired").asBoolean() || stale(d,rev,source)
                || !matches || !digest("P03-1",batch,b.get("file_hash"),id,rev,source,report).equals(supplied)
                || !report.path("issues").isEmpty() || report.path("paths").isEmpty()) throw conflict("E110");
        if (warning) throw new Failure(422,Map.of("code","W201"));
        try {
            Dp01001MappingRules.validate((ArrayNode)d.get("substitutions"),d.path("catalog").get("skus"));
        } catch (Dp01001MappingRules.Rejection ex) {
            throw new Failure(ex.status,ex.detail);
        }
        UUID request=UUID.randomUUID();
        db.update("""
            INSERT INTO dp.mapping_revision(draft_id,rev,paths,substitutions,actor,action,request_id,idem,payload)
            VALUES(?,?,?::jsonb,?::jsonb,?,'import',?,?,?::jsonb)
            """,id,rev+1,report.get("paths").toString(),d.get("substitutions").toString(),actor,request,key,payload);
        if (db.update("UPDATE dp.mapping_draft SET rev=rev+1 WHERE id=? AND rev=?",id,rev)!=1) throw conflict("E107");
        var receipt=Map.of("rev",rev+1,"request_id",request,"rows",report.get("paths").size());
        if (db.update("""
            UPDATE dp.mapping_import SET status='APPLIED',receipt=?::jsonb WHERE id=? AND expires_at>clock_timestamp()
            """,json.writeValueAsString(receipt),batch)!=1) throw conflict("E110");
        audit(d,"import",request);
        return receipt;
    }
}

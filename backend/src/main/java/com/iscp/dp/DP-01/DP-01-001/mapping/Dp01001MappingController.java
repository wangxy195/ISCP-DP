package com.iscp.dp.dp01.dp01001.mapping;

import java.util.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.ArrayNode;
import tools.jackson.databind.node.ObjectNode;
import static com.iscp.dp.dp01.dp01001.mapping.Dp01001MappingRules.*;

@RestController
@RequestMapping("/api/dp/v1")
@Transactional
public class Dp01001MappingController {
    private final JdbcTemplate db;
    private final JsonMapper json;
    private final String actor;

    public Dp01001MappingController(JdbcTemplate db,JsonMapper json,@Value("${DP_PRODUCT_READER:editor}") String actor) {
        this.db=db;
        this.json=json;
        this.actor=actor;
    }

    @GetMapping("/mapping-draft")
    public ResponseEntity<?> draft(@RequestParam("scope_id") String scope) {
        return run(scope,null,"read",null,null,null);
    }

    @PostMapping("/versions/{id}/paths/{op:preview|split}")
    public ResponseEntity<?> path(@RequestParam("scope_id") String scope,@PathVariable long id,@PathVariable String op,
            @RequestHeader(value="If-Match",required=false) Long rev,
            @RequestHeader(value="Idempotency-Key",required=false) String key,@RequestBody ObjectNode body) {
        return run(scope,id,op,rev,op.equals("preview")?null:key,body);
    }

    @PutMapping("/versions/{id}/substitutions")
    public ResponseEntity<?> links(@RequestParam("scope_id") String scope,@PathVariable long id,
            @RequestHeader(value="If-Match",required=false) Long rev,
            @RequestHeader(value="Idempotency-Key",required=false) String key,@RequestBody ObjectNode body) {
        return run(scope,id,"links",rev,key,body);
    }

    private ResponseEntity<?> ok(Object body) {
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(body);
    }

    private ResponseEntity<?> run(String scope,Long id,String op,Long rev,String key,ObjectNode body) {
        scope=scope.strip();
        if (scope.isEmpty() || scope.length()>64) return ResponseEntity.status(422).build();
        var roles=db.queryForList("""
            SELECT full_scope AND role='editor' FROM dp.grant_scope
            WHERE tenant='T-DEMO' AND bu='MBG' AND model=? AND actor=?
            """,Boolean.class,scope,actor);
        if (roles.isEmpty()) return ResponseEntity.status(404).body(Map.of("detail","Not Found"));
        if (!roles.contains(true)) return ResponseEntity.status(403).body(Map.of("detail","E108"));
        // Lock the header first, then read its revision in a new statement after any concurrent save.
        var drafts=db.queryForList("""
            SELECT d.id,d.rev,v.is_current FROM dp.mapping_draft d JOIN dp.product_version v ON v.id=d.base_id
            WHERE v.tenant='T-DEMO' AND v.bu='MBG' AND v.model=? AND (?::bigint IS NULL OR d.id=?)
            ORDER BY d.id DESC LIMIT 1 FOR UPDATE OF d
            """,scope,id,id);
        if (drafts.isEmpty()) return ResponseEntity.status(404).body(Map.of("detail","Not Found"));
        var header=drafts.getFirst();
        Long did=((Number)header.get("id")).longValue();
        var draft=json.readTree(db.queryForObject("""
            SELECT to_jsonb(t)::text FROM (SELECT d.id,d.code,v.model,d.source_ref,d.rev,r.paths,
            r.substitutions,d.catalog,d.state FROM dp.mapping_draft d JOIN dp.product_version v ON v.id=d.base_id
            JOIN dp.mapping_revision r ON r.draft_id=d.id AND r.rev=d.rev WHERE d.id=?) t
            """,String.class,did));
        if (op.equals("read")) return ok(draft);
        try {
            if (rev==null || rev<1 || (!op.equals("preview") && (key==null || key.isEmpty() || key.length()>128)))
                throw new Rejection("E102");
            boolean links=op.equals("links"),save=op.equals("split");
            if (links) {
                if (body.size()!=1 || !(body.get("substitutions") instanceof ArrayNode values)) throw new Rejection("E102");
                normalize(values);
            } else {
                if (body.size()!=(save?5:4)) throw new Rejection("E102");
                for (String k:List.of("target_mtm","path_id","reason"))
                    body.put(k,field(body,k,k.equals("reason")?512:64));
                body.put("effective_date",day(body,"effective_date"));
                if (save) {
                    try {
                        body.put("preview_token",UUID.fromString(field(body,"preview_token",36)).toString());
                    } catch (IllegalArgumentException ex) { throw new Rejection("E102"); }
                }
            }
            body.put("rev",rev);
            String payload=json.writeValueAsString(body);
            if (key!=null) {
                var previous=db.queryForList("""
                    SELECT payload=?::jsonb AS matches,rev,request_id FROM dp.mapping_revision
                    WHERE draft_id=? AND actor=? AND action=? AND idem=?
                    """,payload,did,actor,op,key);
                if (!previous.isEmpty()) {
                    var result=previous.getFirst();
                    if (!Boolean.TRUE.equals(result.remove("matches"))) throw new Rejection("E109");
                    return ok(result);
                }
            }
            if (!draft.path("state").asString().equals("draft") || !Boolean.TRUE.equals(header.get("is_current"))
                    || draft.path("rev").asLong()!=rev) throw new Rejection("E107","current",draft);

            var paths=(ArrayNode)draft.get("paths");
            var substitutions=(ArrayNode)draft.get("substitutions");
            if (links) {
                var proposed=(ArrayNode)body.get("substitutions");
                validate(proposed,draft.path("catalog").path("skus"));
                if (proposed.equals(substitutions)) return ok(Map.of("rev",rev,"unchanged",true));
                substitutions=proposed;
            } else {
                int index=0;
                while (index<paths.size() && !paths.get(index).path("path_id").equals(body.path("path_id"))) index++;
                if (index==paths.size()) throw new Rejection("E107");
                var old=(ObjectNode)paths.get(index);
                var patches=split(old,draft.path("catalog").path("parents"),body);
                var token=body.remove("preview_token");
                String inputs=json.writeValueAsString(body),changes=json.writeValueAsString(patches);
                if (!save) {
                    if (patches.equals(List.of(old))) return ok(Map.of("unchanged",true,"before",old,"after",patches));
                    UUID proof=UUID.randomUUID();
                    var expires=db.queryForObject("""
                        INSERT INTO dp.mapping_preview(token,draft_id,actor,rev,payload,proposed,expires)
                        VALUES(?,?,?,?,?::jsonb,?::jsonb,clock_timestamp()+interval '5 minutes') RETURNING expires
                        """,java.time.OffsetDateTime.class,proof,did,actor,rev,inputs,changes);
                    return ok(Map.of("preview_token",proof,"before",old,"after",patches,"expires",expires));
                }
                boolean valid=db.queryForObject("""
                    SELECT EXISTS(SELECT 1 FROM dp.mapping_preview WHERE token=?::uuid AND draft_id=? AND actor=?
                        AND rev=? AND expires>clock_timestamp() AND payload=?::jsonb AND proposed=?::jsonb)
                    """,Boolean.class,token.asString(),did,actor,rev,inputs,changes);
                if (!valid) throw new Rejection("E110");
                paths.remove(index);
                for (var patch:patches) paths.insert(index++,patch);
            }
            UUID request=UUID.randomUUID();
            db.update("""
                INSERT INTO dp.mapping_revision(draft_id,rev,paths,substitutions,actor,action,request_id,idem,payload)
                VALUES(?,?,?::jsonb,?::jsonb,?,?,?,?,?::jsonb)
                """,did,rev+1,json.writeValueAsString(paths),json.writeValueAsString(substitutions),actor,op,request,key,payload);
            db.update("UPDATE dp.mapping_draft SET rev=rev+1 WHERE id=?",did);
            db.update("INSERT INTO dp.audit(request_id,actor,model,action,result) VALUES(?,?,?,?,'200')",
                request,actor,scope,"DP-01-001."+op);
            return ok(Map.of("rev",rev+1,"request_id",request));
        } catch (Rejection ex) {
            return ResponseEntity.status(ex.status).body(Map.of("detail",ex.detail));
        }
    }
}

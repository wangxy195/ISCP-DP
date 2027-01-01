package com.iscp.dp.access;

import java.util.*;
import org.springframework.http.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Read evidence only after checking the current scope, regional grant and version. */
@Transactional
public abstract class EvidenceController extends RegionController {
    protected static final JsonMapper JSON = JsonMapper.builder().build();

    protected EvidenceController(JdbcTemplate db,String feature,String prefix) {
        super(db,feature,prefix);
    }

    protected record Grant(boolean metrics, boolean reviewer, List<String> children, Set<String> roles, boolean download) {}
    public record Context(String scope, String region, String actor, Grant grant) {}
    protected interface Read { Object run(Context c); }

    public static class Denied extends RuntimeException {
        public final int status;
        public final Object detail;
        public Denied(int status,Object detail) {
            this.status=status;
            this.detail=detail;
        }
    }

    protected void require(boolean allowed) {
        if (!allowed) throw new Denied(403,Map.of("code","E101","error_id",feature+".E101"));
    }

    protected static <T> T first(List<T> rows) {
        if (rows.isEmpty()) throw new Denied(404,"Not Found");
        return rows.getFirst();
    }

    protected Grant grant(String model,String region,String actor) {
        var roles=db.queryForList("""
            SELECT role,full_scope,quantity FROM dp.grant_scope
            WHERE tenant='T-DEMO' AND bu='MBG' AND model=? AND actor=?
            """,model,actor);
        first(roles);
        var full=roles.stream().filter(r -> Boolean.TRUE.equals(r.get("full_scope"))).toList();
        boolean customer=prefix.equals("customer:");
        if (full.isEmpty() && !customer) throw new Denied(403,"E108");
        boolean quantity=prefix.isEmpty() || prefix.equals("channel:") ||
            (full.isEmpty()?roles:full).stream().anyMatch(r -> Boolean.TRUE.equals(r.get("quantity")));
        boolean reviewer=full.stream().anyMatch(r -> Set.of("editor","reviewer").contains(r.get("role")));
        return first(db.query("""
            SELECT metrics,customer_ids,download FROM dp.sale_access WHERE model=? AND region=? AND actor=?
            """,(rs,i) -> {
            List<String> children=List.of();
            if (customer) {
                var ids=rs.getArray(2);
                if (ids==null) throw new Denied(404,"Not Found");
                var values=Arrays.asList((String[])ids.getArray());
                if (values.isEmpty() || (full.isEmpty() && values.contains("*")))
                    throw new Denied(404,"Not Found");
                if (!values.contains("*")) children=values;
            }
            var allowed=new TreeSet<String>();
            if (!children.isEmpty()) allowed.add("limited");
            else for (var role:full) allowed.add((String)role.get("role"));
            return new Grant(quantity && rs.getBoolean(1),reviewer && children.isEmpty(),children,
                allowed,children.isEmpty() && rs.getBoolean(3));
        },model,region,actor));
    }

    protected void log(Context context,String action,int status,String reference) {}

    protected ResponseEntity<?> read(String scope,String region,String actor,String action,String reference,Read read) {
        if (scope==null || region==null || actor==null || !actor.matches("[a-z0-9]{1,32}") ||
                scope.isBlank() || region.isBlank() || scope.strip().length()>64 || region.strip().length()>64)
            return ResponseEntity.status(422).build();
        scope=scope.strip();
        region=region.strip();
        Context context=new Context(scope,prefix+region,actor,null);
        int status=200;
        Object response;
        try {
            if (region.contains(":")) throw new Denied(404,"Not Found");
            context=new Context(scope,prefix+region,actor,grant(scope,prefix+region,actor));
            response=read.run(context);
        } catch (Denied ex) {
            status=ex.status;
            response=Map.of("detail",ex.detail);
        }
        log(context,action,status,reference);
        return ResponseEntity.status(status).cacheControl(CacheControl.noStore()).body(response);
    }

    private String report(Context c,UUID version) {
        var row=first(db.queryForList("""
            SELECT state,doc->>'report_id' AS report FROM dp.sale_version WHERE id=? AND model=? AND region=?
            """,version,c.scope,c.region));
        require(c.grant.metrics && ("CONFIRMED".equals(row.get("state")) || c.grant.reviewer));
        return (String)row.get("report");
    }

    protected JsonNode evidence(UUID version,String id) {
        return JSON.readTree(first(db.queryForList("""
            SELECT evidence::text FROM dp.sale_check WHERE version_id=? AND id=?::uuid
            """,String.class,version,id)));
    }

    @GetMapping("/checks/{id}")
    public ResponseEntity<?> checks(@PathVariable UUID id,@RequestParam("scope_id") String scope,
            @RequestParam String region,@RequestHeader(value="X-Demo-Actor",required=false) String actor) {
        return read(scope,region,actor,"GET.check_result",id.toString(),c -> {
            require(c.grant.metrics && c.grant.reviewer);
            var v=first(db.queryForList("""
                SELECT v.id,v.doc->>'job' AS job FROM dp.sale_action a JOIN dp.sale_version v
                  ON a.version_id=v.id AND a.model=v.model AND a.region=v.region
                WHERE a.request_id=? AND a.model=? AND a.region=? AND a.op='checks'
                """,id,c.scope,c.region));
            if (id.toString().equals(v.get("job"))) return Map.of("state","CHECKING");
            return JSON.readTree(first(db.queryForList("""
                SELECT to_jsonb(t)::text FROM dp.sale_check t WHERE version_id=? AND id=?
                """,String.class,v.get("id"),id)));
        });
    }

    protected Object timeline(List<JsonNode> actions,UUID version,String report,String requestNo) {
        return actions;
    }

    @GetMapping("/history")
    public ResponseEntity<?> history(@RequestParam("scope_id") String scope,@RequestParam String region,
            @RequestParam("version_id") UUID version,@RequestParam(value="request_id",required=false) UUID request,
            @RequestParam(value="request_no",defaultValue="") String number,
            @RequestHeader(value="X-Demo-Actor",required=false) String actor) {
        return read(scope,region,actor,"GET.history",version+"/"+request+"/"+number,c -> {
            String id=report(c,version);
            require(c.grant.children.isEmpty());
            var actions=db.query("""
                SELECT to_jsonb(a)::text FROM (SELECT actor,op,request_id,created,note,result FROM dp.sale_action
                    WHERE version_id=? AND (?::uuid IS NULL OR request_id=?) ORDER BY created) a
                """,(rs,i) -> JSON.readTree(rs.getString(1)),version,request,request);
            return timeline(actions,version,id,number);
        });
    }

    protected Object project(JsonNode row,List<String> children) {
        require(children.isEmpty());
        return row;
    }

    @GetMapping("/records/{key}")
    public ResponseEntity<?> detail(@RequestParam("scope_id") String scope,@RequestParam String region,
            @RequestParam("version_id") UUID version,@PathVariable String key,
            @RequestHeader(value="X-Demo-Actor",required=false) String actor) {
        return read(scope,region,actor,"GET.detail",version+"/"+key,c -> {
            if (key.isBlank() || key.strip().length()>64) throw new Denied(422,"Invalid record");
            String id=report(c,version);
            for (JsonNode row:evidence(version,id).path("rows")) {
                if (key.strip().equals(row.path("source_ref").asString())) {
                    Object visible=project(row,c.grant.children);
                    if (visible!=null) return visible;
                }
            }
            throw new Denied(404,"Not Found");
        });
    }
}

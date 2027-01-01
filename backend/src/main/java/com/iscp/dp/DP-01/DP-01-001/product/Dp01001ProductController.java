package com.iscp.dp.dp01.dp01001.product;

import java.time.LocalDate;
import java.util.*;
import org.springframework.http.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/dp/v1")
@Transactional
class Dp01001ProductController {
    private final JdbcTemplate db;
    Dp01001ProductController(JdbcTemplate db) { this.db=db; }

    private ResponseEntity<?> respond(String model,int status,Object items) {
        UUID id=UUID.randomUUID();
        db.update("INSERT INTO dp.audit(request_id,actor,model,action,result) VALUES (?,'editor',?,'DP-01-001.read',?)",
            id,model,Integer.toString(status));
        return ResponseEntity.status(status).cacheControl(CacheControl.noStore())
            .header("X-Request-ID",id.toString())
            .body(status==200 ? Map.of("request_id",id,"items",items) : Map.of("detail",items));
    }

    private List<String> allowed() {
        return db.queryForList("""
            SELECT DISTINCT model FROM dp.grant_scope WHERE tenant='T-DEMO' AND bu='MBG'
            AND actor='editor' AND full_scope ORDER BY model
            """,String.class);
    }

    @GetMapping("/product-scopes")
    ResponseEntity<?> scopes() { return respond("*",200,allowed()); }

    @GetMapping("/versions")
    ResponseEntity<?> versions(@RequestParam("scope_id") String scope) {
        if(scope.isEmpty() || scope.length()>64) return ResponseEntity.status(422).build();
        if(!allowed().contains(scope)) return respond(scope,404,"Not found");
        return respond(scope,200,db.queryForList("""
            SELECT id,version_code,snapshot_id,window_from::text,window_to::text,is_current
            FROM dp.product_version WHERE tenant='T-DEMO' AND bu='MBG' AND model=?
            ORDER BY is_current DESC,version_code DESC
            """,scope));
    }

    @GetMapping("/versions/{id}/tree")
    ResponseEntity<?> tree(@PathVariable long id,@RequestParam("scope_id") String scope,
            @RequestParam("as_of") LocalDate day,@RequestParam(defaultValue="") String q,
            @RequestParam(name="parent_id",defaultValue="") String parent) {
        if(!allowed().contains(scope)) return respond(scope,404,"Not found");
        var valid=db.queryForList("""
            SELECT window_from<=? AND window_to>? FROM dp.product_version WHERE tenant='T-DEMO'
            AND bu='MBG' AND model=? AND id=?
            """,Boolean.class,day,day,scope,id);
        if(valid.isEmpty()) return respond(scope,404,"Not found");
        if(!valid.getFirst()) return respond(scope,422,"E102");
        String[] parts=parent.isEmpty()?new String[0]:parent.split("/",-1);
        if(parent.length()>192 || q.length()>64 || parts.length>3 || Arrays.asList(parts).contains(""))
            return respond(scope,422,"Invalid parent");
        String[] columns={"family","model_code","mtm"};
        String sql="""
            WITH active AS (SELECT sku,family,model_code,mtm,valid_from::text,valid_to::text,
            in_scope AS plannable,color,memory,storage,count(*) OVER(PARTITION BY sku) AS matches
            FROM dp.product_path WHERE version_id=? AND valid_from<=? AND valid_to>?)
            """;
        String where=" FROM active WHERE true";
        List<Object> args=new ArrayList<>(List.of(id,day,day));
        for(int i=0;i<parts.length;i++) {
            where+=" AND "+columns[i]+"=?";
            args.add(parts[i]);
        }
        q=q.strip();
        if(!q.isEmpty() || parts.length==3) {
            sql+="SELECT *"+where+" AND (strpos(lower(sku),lower(?))>0 OR ? IN (family,model_code,mtm)) ORDER BY (sku=?) DESC,sku LIMIT 50";
            args.addAll(List.of(q,q,q));
        } else {
            String col=columns[parts.length];
            sql+="SELECT "+col+" AS node,max(matches) AS matches"+where+" GROUP BY "+col+" ORDER BY "+col+" LIMIT 50";
        }
        var rows=db.queryForList(sql,args.toArray());
        for(var row:rows)
            if(((Number)row.remove("matches")).intValue()!=1) return respond(scope,409,"E103");
        return respond(scope,200,rows);
    }
}

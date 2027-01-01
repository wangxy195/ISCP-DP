package com.iscp.dp.access;

import java.util.*;
import org.springframework.http.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;

public abstract class RegionController {
    protected final JdbcTemplate db;
    protected final String feature;
    protected final String prefix;

    protected RegionController(JdbcTemplate db, String feature, String prefix) {
        this.db = db;
        this.feature = feature;
        this.prefix = prefix;
    }

    @Transactional
    @GetMapping("/regions")
    public ResponseEntity<?> regions(@RequestParam("scope_id") String scope,
                              @RequestHeader(name="X-Demo-Actor", required=false) String actor) {
        scope=scope.strip();
        if(actor==null || !actor.matches("[a-z0-9]{1,32}") || scope.isEmpty() || scope.length()>64)
            return ResponseEntity.status(422).build();
        boolean customer=prefix.equals("customer:");
        var grants=db.queryForList("""
            SELECT full_scope FROM dp.grant_scope WHERE tenant='T-DEMO' AND bu='MBG'
            AND model=? AND actor=?
            """,Boolean.class,scope,actor);
        int status=grants.isEmpty()?404:customer || grants.contains(true)?200:403;
        if(prefix.equals("audit:"))
            db.update("INSERT INTO dp.audit(request_id,actor,model,action,result) VALUES (?,?,?,?,?)",
                UUID.randomUUID(),actor,scope,"DP-09-005.GET.regions",Integer.toString(status));
        if(status!=200) return ResponseEntity.status(status).body(Map.of("detail",status==403?"E108":"Not found"));
        var regions=db.queryForList("""
            SELECT region FROM dp.sale_access WHERE model=? AND actor=? AND starts_with(region,?)
            AND (NOT ? OR cardinality(customer_ids)>0) ORDER BY region
            """,String.class,scope,actor,prefix,customer).stream()
            .map(region->region.substring(prefix.length())).filter(region->!region.contains(":")).toList();
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(regions);
    }
}

package com.iscp.dp.access;

import java.util.*;
import org.springframework.http.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/dp/v1/features")
class RegionController {
    private final JdbcTemplate db;
    RegionController(JdbcTemplate db) { this.db=db; }

    private static final Map<String,String> PREFIX=Map.ofEntries(
        Map.entry("dp01002",""), Map.entry("dp01003","channel:"),
        Map.entry("dp01004","customer:"), Map.entry("dp01005","demand:"),
        Map.entry("dp01007","cycle:"), Map.entry("dp01008","freeze:"),
        Map.entry("dp01009","handover:"), Map.entry("dp01011","submission:"),
        Map.entry("dp01012","calendar:"), Map.entry("dp01013","template:"),
        Map.entry("dp09001","comparison:"), Map.entry("dp09005","audit:"),
        Map.entry("dp10005","quality:"));

    @Transactional
    @GetMapping("/{feature}/regions")
    ResponseEntity<?> regions(@PathVariable String feature,@RequestParam("scope_id") String scope,
                              @RequestHeader(name="X-Demo-Actor", required=false) String actor) {
        String prefix=PREFIX.get(feature);
        if(prefix==null) return ResponseEntity.notFound().build();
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

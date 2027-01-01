package com.iscp.dp.review;

import java.util.*;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/dp/v1/demo")
class ReviewController {
    private final JdbcTemplate db;
    ReviewController(JdbcTemplate db) { this.db=db; }

    record Command(String model, String action, UUID id, Integer rev) {}
    private static final Map<String,String> ROLES = Map.of(
        "list","","submit","editor","approve","reviewer","publish","publisher","export","auditor");

    @Transactional
    @PostMapping("/reviews")
    ResponseEntity<?> review(@RequestHeader(value="X-Demo-Actor",required=false) String actor,
                             @RequestBody Command c) {
        if (actor==null || !actor.matches("[a-z]{1,20}") || c.model()==null ||
            !c.model().matches("[A-Z0-9-]{1,48}") || c.action()==null ||
            !ROLES.containsKey(c.action()) || (c.rev()!=null && c.rev()<1))
            return ResponseEntity.status(422).build();
        UUID request=UUID.randomUUID();
        Map<String,Object> result=new HashMap<>();
        result.put("request_id",request);
        List<String> roles=db.queryForList("""
            SELECT role FROM dp.grant_scope WHERE tenant='T-DEMO' AND bu='MBG' AND actor=? AND model=?
            """,String.class,actor,c.model());
        String role=ROLES.get(c.action());
        int status=roles.isEmpty() ? 404 : !role.isEmpty() && !roles.contains(role) ? 403 :
            execute(actor,c,result);
        db.update("INSERT INTO dp.audit(request_id,actor,model,action,result) VALUES (?,?,?,?,?)",
            request,actor,c.model(),c.action(),Integer.toString(status));
        return ResponseEntity.status(status).body(result);
    }

    private int execute(String actor, Command c, Map<String,Object> result) {
        switch(c.action()) {
            case "list","export" -> result.put("items",db.queryForList("""
                SELECT id,editor,state,rev FROM dp.review WHERE tenant='T-DEMO' AND bu='MBG'
                AND model=? ORDER BY id LIMIT 50
                """,c.model()));
            case "submit" -> {
                UUID id=UUID.randomUUID();
                db.update("INSERT INTO dp.review(id,tenant,bu,model,editor) VALUES (?,'T-DEMO','MBG',?,?)",
                    id,c.model(),actor);
                result.put("id",id);
                result.put("rev",1);
            }
            default -> {
                var rows=db.queryForList("""
                    SELECT editor,state,rev FROM dp.review WHERE tenant='T-DEMO' AND bu='MBG'
                    AND model=? AND id=? FOR UPDATE
                    """,c.model(),c.id());
                if(rows.isEmpty()) return 404;
                var row=rows.getFirst();
                boolean approve="approve".equals(c.action());
                if(approve && actor.equals(row.get("editor"))) return 403;
                if(c.rev()==null || c.rev().intValue()!=((Number)row.get("rev")).intValue() ||
                    !(approve?"submitted":"approved").equals(row.get("state"))) return 409;
                if(approve) {
                    db.update("UPDATE dp.review SET state='approved', reviewer=?, rev=rev+1 WHERE id=?",actor,c.id());
                } else {
                    db.update("UPDATE dp.review SET state='published', rev=rev+1 WHERE id=?",c.id());
                    for(String target:List.of("mock-a","mock-b"))
                        db.update("INSERT INTO dp.delivery(event_id,target) VALUES (?,?)",c.id(),target);
                }
                result.put("id",c.id());
                result.put("rev",c.rev()+1);
            }
        }
        return 200;
    }
}

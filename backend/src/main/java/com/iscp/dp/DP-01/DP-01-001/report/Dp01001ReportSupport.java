package com.iscp.dp.dp01.dp01001.report;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.*;
import java.time.temporal.ChronoUnit;
import java.util.*;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.ObjectNode;

@Transactional
public abstract class Dp01001ReportSupport {
    protected final JdbcTemplate db;
    protected final JsonMapper json;

    protected Dp01001ReportSupport(JdbcTemplate db, JsonMapper json) {
        this.db=db;
        this.json=json;
    }

    static class Fault extends RuntimeException {
        final int status;
        final Object detail;
        Fault(int status,Object detail) {
            this.status=status;
            this.detail=detail;
        }
    }

    @ExceptionHandler(Fault.class)
    public ResponseEntity<?> fault(Fault ex) {
        return ResponseEntity.status(ex.status).body(Map.of("detail",ex.detail));
    }

    protected static <T> T one(List<T> rows) {
        if (rows.isEmpty()) throw new Fault(404,"Not Found");
        return rows.getFirst();
    }

    protected record Access(boolean reviewer,boolean publisher,boolean editor,boolean quantity) {}

    protected Access access(String scope,String actor) {
        if (!actor.matches("[a-z0-9]{1,32}") || scope.isBlank() || scope.length()>64)
            throw new Fault(422,"Invalid scope or actor");
        var rows=db.queryForList("""
            SELECT role,quantity,full_scope FROM dp.grant_scope
            WHERE tenant='T-DEMO' AND bu='MBG' AND model=? AND actor=?
            """,scope,actor);
        one(rows);
        var roles=new HashSet<String>();
        boolean quantity=false;
        for (var row:rows) {
            if (!Boolean.TRUE.equals(row.get("full_scope"))) continue;
            roles.add((String)row.get("role"));
            quantity|=Boolean.TRUE.equals(row.get("quantity"));
        }
        if (roles.isEmpty()) throw new Fault(403,"E108");
        return new Access(roles.contains("reviewer"),roles.contains("publisher"),roles.contains("editor"),quantity);
    }

    protected Map<String,Object> snapshot(String actor,String scope,String kind,Object filters,Object rows,boolean quantity) {
        UUID id=UUID.randomUUID();
        db.update("""
            INSERT INTO dp.report_snapshot(id,actor,model,kind,needs_quantity,needs_file,filters,rows)
            VALUES(?,?,?,?,?,?,?::jsonb,?::jsonb)
            """,id,actor,scope,kind,quantity,kind.equals("quality"),json.writeValueAsString(filters),json.writeValueAsString(rows));
        return new LinkedHashMap<>(Map.of("report_id",id,"rows",rows,"filters",filters));
    }

}

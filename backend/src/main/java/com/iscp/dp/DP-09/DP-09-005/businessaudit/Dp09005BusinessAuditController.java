package com.iscp.dp.dp09.dp09005.businessaudit;

import com.iscp.dp.workflow.CheckController;
import com.iscp.dp.workflow.PlanningSource;
import java.util.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import org.springframework.http.ResponseEntity;


@RestController
@RequestMapping("/api/dp/v1/features/dp09005")
public class Dp09005BusinessAuditController extends CheckController {
    public Dp09005BusinessAuditController(JdbcTemplate db) {
        super(db, "DP-09-005", "audit:", "object_id=PLAN revision=R1 request_no=Q9",
            "DP-10-006", "object_id revision request_no before_value after_value request_ref",
            "LOG-01", "审计差量", Dp09005BusinessAuditRules::new);
    }

    private static final String[] FIELDS=("source_ref day object_id revision request_no audit_action operator "+
        "principal change_reason occurred_at diff_ref snapshot source_id master_snapshot cutoff rule").split(" ");

    @Override
    protected void log(Context c,String action,int status,String reference) {
        if (action.equals("COMMAND")) return;
        String input=c.region()+"/"+reference;
        String tag;
        try {
            tag=HexFormat.of().formatHex(java.security.MessageDigest.getInstance("SHA-256")
                .digest(input.getBytes(java.nio.charset.StandardCharsets.UTF_8)));
        } catch (java.security.NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
        db.update("INSERT INTO dp.audit(request_id,actor,model,action,result) VALUES(?,?,?,?,?)",
            UUID.randomUUID(),c.actor(),c.scope(),feature+"."+action+"."+tag,Integer.toString(status));
    }

    @Override
    protected Object timeline(List<JsonNode> actions,UUID version,String report,String requestNo) {
        var changes=new ArrayList<Map<String,Object>>();
        var chain=new ArrayList<Map<String,Object>>();
        var attempts=new ArrayList<Map<String,Object>>();
        var output=Map.of("changes",changes,"timeline",chain,"attempts",attempts);
        if (report==null) return output;
        JsonNode data=evidence(version,report);
        for (JsonNode row:data.path("rows")) {
            if (!row.path("code").asString().isEmpty()) continue;
            if (!requestNo.isEmpty() && !requestNo.equals(row.path("request_no").asString())) continue;
            var change=new LinkedHashMap<String,Object>();
            for (String field:FIELDS) change.put(field,row.get(field));
            changes.add(change);
        }
        if (changes.isEmpty()) return output;
        for (var action:actions) {
            var result=action.path("result");
            if (!data.path("rev").equals(result.path("audit_revision"))) continue;
            var item=new LinkedHashMap<String,Object>();
            for (String field:List.of("actor","created","op","request_id")) item.put(field,action.get(field));
            item.put("revision",data.get("rev"));
            for (String field:List.of("event_id","release_id"))
                item.put(field,result.has(field)?result.get(field):result.path("event").get(field));
            item.put("target",result.get("destination"));
            item.put("receipt",result.get("receipt"));
            var status=result.has("status")?result.path("status"):result.path("state");
            item.put("status",status.isMissingNode()?null:status);
            if ("failed".equals(status.asString(""))) attempts.add(item);
            else if (!(result.hasNonNull("receipt") && result.path("applied").isBoolean() && !result.path("applied").asBoolean())) chain.add(item);
        }
        return output;
    }

    @RequestMapping(value="/history",method={RequestMethod.POST,RequestMethod.PUT,
        RequestMethod.DELETE,RequestMethod.PATCH})
    public ResponseEntity<?> denyEdit(@RequestParam("scope_id") String scope,@RequestParam String region,
            @RequestHeader(value="X-Demo-Actor",required=false) String actor,
            jakarta.servlet.http.HttpServletRequest request) {
        return read(scope,region,actor,request.getMethod()+".deny_history_edit","",c -> {
            throw new Denied(403,Map.of("code","E101","rule","R04",
                "reason","历史日志只读，修改尝试已记录"));
        });
    }

    @Override
    protected tools.jackson.databind.JsonNode content(tools.jackson.databind.JsonNode rows) {
        return selectFields(rows,"source_ref day object_id revision request_no audit_action operator principal change_reason occurred_at diff_ref snapshot source_id master_snapshot cutoff rule");
    }

    @Override
    protected String differenceColumns() {
        return "source_ref day object_id revision request_no audit_action operator principal change_reason occurred_at diff_ref snapshot source_id master_snapshot cutoff rule before_value after_value result_value reason code";
    }

    @Override
    protected String publicationPath() { return "change-chain"; }
}

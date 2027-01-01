package com.iscp.dp.dp02.dp02001.orders;

import com.iscp.dp.workflow.CheckController;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.*;
import java.util.*;

@RestController
@RequestMapping("/api/dp/v1/features/dp02001")
public class Dp02001OrdersController extends CheckController {
    private static final String OUTPUT="source_ref day order_no line_no delivery_batch change_seq ordered_qty shipped_qty cancelled_qty open_qty actual_qty unit source_id snapshot cutoff";
    public Dp02001OrdersController(JdbcTemplate db) {
        super(db,"DP-02-001","orders:","order_no=SO01 line_no=001 delivery_batch=B01","DP-06-001",
            "order_no line_no delivery_batch ordered_qty shipped_qty cancelled_qty change_seq event_type shipment_id reversal_ref updated_at received_at source_system",
            "ERP-DEMO-01","未交量",Dp02001OrdersRules::new);
    }
    @Override protected String differenceColumns() { return OUTPUT+" previous code reason raw events"; }
    @Override protected String publicationPath() { return "order-balances"; }
    @Override protected JsonNode content(JsonNode rows) { return selectFields(rows,OUTPUT); }

    @Override protected ObjectNode execute(Context c,String op,int rev,ObjectNode body,UUID request) {
        if ("save".equals(op) && body.path("incremental").asBoolean(false)) {
            ensure(body.hasNonNull("lines") && !body.get("lines").isEmpty(),"E102");
            var combined=JSON.createArrayNode();
            if(body.hasNonNull("version_id")) {
                combined.addAll((ArrayNode)version(c,UUID.fromString(body.get("version_id").asString())).path("doc").get("lines"));
            } else {
                var prior=db.queryForList("""
                    SELECT (v.doc->'lines')::text FROM dp.sale_event e JOIN dp.sale_version v ON v.id=e.version_id
                    WHERE e.model=? AND e.region=? ORDER BY e.generation DESC LIMIT 1
                    """,String.class,c.scope(),c.region());
                if(!prior.isEmpty()) combined.addAll((ArrayNode)JSON.readTree(prior.getFirst()));
            }
            var seen=new HashSet<JsonNode>();
            combined.forEach(seen::add);
            for(var line:body.get("lines")) if(seen.add(line)) combined.add(line);
            ensure(combined.size()<=10000,"E109");
            body=body.deepCopy();
            body.set("lines",combined);
        }
        return super.execute(c,op,rev,body,request);
    }
}

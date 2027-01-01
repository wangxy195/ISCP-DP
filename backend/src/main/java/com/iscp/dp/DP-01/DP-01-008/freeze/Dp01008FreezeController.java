package com.iscp.dp.dp01.dp01008.freeze;

import com.iscp.dp.workflow.CheckController;
import com.iscp.dp.workflow.PlanningSource;
import java.util.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import org.springframework.http.ResponseEntity;


@RestController
@RequestMapping("/api/dp/v1/features/dp01008")
public class Dp01008FreezeController extends CheckController {
    public Dp01008FreezeController(JdbcTemplate db) {
        super(db, "DP-01-008", "freeze:", "version_type=工作版 bucket=B03 role=销售",
            "DP-05-004", "version_type bucket role ordinal frozen applicant object_id quantity expires_at",
            "WIN-01", "编辑权", Dp01008FreezeRules::new);
    }

    @Override
    protected void window(JsonNode evidence) {
        var now=db.queryForObject("SELECT clock_timestamp()",java.time.OffsetDateTime.class);
        for (var row:evidence.get("rows")) {
            if (!row.hasNonNull("exception")) continue;
            var expiry=java.time.OffsetDateTime.parse(row.path("exception").path("expires_at").asString());
            ensure(expiry.isAfter(now),"E105");
        }
    }

    @Override
    protected String differenceColumns() {
        return "source_ref day version_type bucket role applicant ordinal frozen first_open freeze_band result_value restricted reason actions exception unit batch segment snapshot source_id previous code raw";
    }

    @Override
    protected String publicationPath() { return "transitions"; }

    @Override
    protected JsonNode content(JsonNode rows) {
        return selectFields(rows,"source_ref day version_type bucket role applicant ordinal frozen first_open freeze_band result_value restricted reason actions exception unit batch segment snapshot source_id");
    }

    private boolean expired(JsonNode row,java.time.OffsetDateTime now) {
        return row.hasNonNull("exception") && !java.time.OffsetDateTime.parse(
            row.get("exception").get("expires_at").asString()).isAfter(now);
    }

    @Override
    protected JsonNode publishedRows(JsonNode rows,boolean historical,java.time.LocalDate day) {
        if (!historical) {
            var now=db.queryForObject("SELECT clock_timestamp()",java.time.OffsetDateTime.class);
            for (var row:rows) if (expired(row,now))
                ((ObjectNode)row).put("result_value","只读").put("reason","半冻结申请已到期").putArray("actions");
        }
        return content(rows);
    }

    private record Cell(ObjectNode state,JsonNode row) {}

    private Cell forecast(Context c,UUID id,String ref) {
        var release=release(c,id,false,"E106");
        var row=row(release,ref);
        require(release.source().config().path("roles").path(row.get("role").asString()).valueStream()
            .anyMatch(user->c.actor().equals(user.asString())));
        var prior=db.queryForList("""
            SELECT result::text FROM dp.sale_action WHERE version_id=? AND op='forecast'
            AND result->>'source_ref'=? ORDER BY (result->>'revision')::int DESC LIMIT 1
            """,String.class,id,ref);
        var state=prior.isEmpty()?JSON.createObjectNode().put("version_id",id.toString()).put("source_ref",ref).put("revision",0)
            .putNull("forecast_id").putNull("parent").put("quantity",0).put("version_type",row.get("version_type").asString())
            .put("object_id",row.get("unit").asString()):(ObjectNode)JSON.readTree(prior.getFirst());
        if (state.hasNonNull("parent")) derivedActions(state,row);
        else if (expired(row,db.queryForObject("SELECT clock_timestamp()",java.time.OffsetDateTime.class))) state.putArray("actions");
        else state.set("actions",row.get("actions"));
        return new Cell(state,row);
    }

    private void derivedActions(ObjectNode state,JsonNode row) {
        var actions=state.putArray("actions");
        if (row.path("freeze_band").asString().equals("自由")) actions.add("edit");
    }

    @GetMapping("/forecast")
    public ResponseEntity<?> forecast(@RequestParam("scope_id") String scope,@RequestParam String region,
            @RequestHeader("X-Demo-Actor") String actor,@RequestParam("version_id") UUID id,@RequestParam("source_ref") String ref) {
        if (!validCode(ref)) return invalid();
        return read(scope,region,actor,"GET.forecast",id.toString(),c -> {
            require(c.grant().metrics() && c.grant().roles().contains("editor"));
            return forecast(c,id,ref.strip()).state;
        });
    }

    record Forecast(UUID version_id,String source_ref,String object_id,String action,UUID forecast_id,Integer quantity,String note) {}

    @PostMapping("/forecast")
    public ResponseEntity<?> update(@RequestParam("scope_id") String scope,@RequestParam String region,
            @RequestHeader("X-Demo-Actor") String actor,@RequestHeader("If-Match") int rev,
            @RequestHeader("Idempotency-Key") String key,@RequestBody ObjectNode raw) {
        if (raw.hasNonNull("quantity") && (!raw.get("quantity").isIntegralNumber() ||
            raw.get("quantity").asLong()<0 || raw.get("quantity").asLong()>999999999)) return invalid();
        Forecast b;
        try { b=JSON.treeToValue(raw,Forecast.class); }
        catch (RuntimeException ex) { return invalid(); }
        if (b.version_id==null || !validCode(b.source_ref) || !validCode(b.object_id) || Objects.toString(b.note,"").strip().length()>200
                || !Set.of("derive","edit").contains(Objects.toString(b.action,""))) return invalid();
        ObjectNode body=JSON.valueToTree(b);
        return dispatch(scope,region,actor,rev,key,"forecast",body.put("note",Objects.toString(b.note,"").strip())
            .put("source_ref",b.source_ref.strip()).put("object_id",b.object_id.strip()));
    }

    @Override
    protected ObjectNode execute(Context c,String op,int rev,ObjectNode body,UUID request) {
        if (!op.equals("forecast")) return super.execute(c,op,rev,body,request);
        var cell=forecast(c,UUID.fromString(body.get("version_id").asString()),body.get("source_ref").asString());
        var state=cell.state;
        require(body.get("object_id").equals(cell.row.get("unit")));
        ensure(rev==state.get("revision").asInt()+1 && state.get("forecast_id").equals(body.get("forecast_id")),"E107");
        var actions=state.path("actions").valueStream().map(JsonNode::asString).toList();
        if (body.get("action").asString().equals("derive")) {
            ensure(actions.contains("derive") && !body.hasNonNull("quantity"),"E106");
            var parent=state.putObject("parent");
            for (String name:List.of("version_id","source_ref","version_type")) parent.set(name,state.get(name));
            state.put("forecast_id",UUID.randomUUID().toString()).put("version_type","工作版");
            derivedActions(state,cell.row);
        } else {
            ensure(actions.contains("edit") || actions.contains("limited_edit"),"E106");
            ensure(body.hasNonNull("quantity"),"E102");
            if (actions.contains("limited_edit"))
                ensure(body.get("quantity").asInt()<=cell.row.path("exception").path("quantity").asInt(),"E109","field","quantity");
            if (!state.hasNonNull("forecast_id")) state.put("forecast_id",UUID.randomUUID().toString());
            state.set("quantity",body.get("quantity"));
        }
        return state.put("revision",rev);
    }
}

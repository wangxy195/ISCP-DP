package com.iscp.dp.dp01.dp01007.cycle;

import com.iscp.dp.workflow.CheckController;
import tools.jackson.databind.node.*;
import tools.jackson.databind.JsonNode;
import java.util.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import org.springframework.http.ResponseEntity;


@RestController
@RequestMapping("/api/dp/v1/features/dp01007")
public class Dp01007CycleController extends CheckController {
    public Dp01007CycleController(JdbcTemplate db) {
        super(db, "DP-01-007", "cycle:", "bu=MBG cycle_id=2027-04 stage=销售申报",
            "DP-01-011", "bu cycle_id stage cutoff lock review",
            "SOP-01", "缓冲天数", Dp01007CycleRules::new);
    }

    @Override
    protected String differenceColumns() {
        return "source_ref day bu cycle_id stage zone segment cutoff_at lock_at review_at shifted_days result_value source_id snapshot previous reason code status overdue recorded_at raw";
    }

    @Override
    protected String publicationPath() { return "cycles"; }

    @Override
    protected JsonNode content(JsonNode rows) {
        return selectFields(rows,"source_ref day bu cycle_id stage zone segment cutoff_at lock_at review_at shifted_days result_value source_id snapshot");
    }

    @GetMapping("/declarations")
    public ResponseEntity<?> declarations(@RequestParam("scope_id") String scope,@RequestParam String region,
            @RequestParam("version_id") UUID version,@RequestParam("source_ref") String ref,@RequestHeader("X-Demo-Actor") String actor) {
        if (!validCode(ref)) return invalid();
        return read(scope,region,actor,"GET.declarations",version.toString(),c -> {
            require(c.grant().metrics() && c.grant().reviewer());
            version(c,version);
            return db.queryForList("""
                SELECT revision,actor,note,status,recorded_at FROM dp.cycle_entry
                WHERE version_id=? AND source_ref=? ORDER BY revision DESC LIMIT 50
                """,version,ref.strip());
        });
    }

    record Declaration(UUID version_id,String source_ref,String note,String action) {}

    @PostMapping("/declarations")
    public ResponseEntity<?> declare(@RequestParam("scope_id") String scope,@RequestParam String region,
            @RequestHeader("X-Demo-Actor") String actor,@RequestHeader("If-Match") int rev,
            @RequestHeader("Idempotency-Key") String key,@RequestBody Declaration b) {
        if (b.version_id==null || !validCode(b.source_ref) || b.note==null || b.note.isBlank() || b.note.strip().length()>500
                || !Set.of("draft","submit").contains(Objects.toString(b.action,""))) return invalid();
        ObjectNode body=JSON.valueToTree(b);
        return dispatch(scope,region,actor,rev,key,"declarations",body.put("note",b.note.strip()).put("source_ref",b.source_ref.strip()));
    }

    @Override
    protected ObjectNode execute(Context c,String op,int rev,ObjectNode body,UUID request) {
        if (!op.equals("declarations")) return super.execute(c,op,rev,body,request);
        UUID id=UUID.fromString(body.get("version_id").asString());
        String ref=body.get("source_ref").asString();
        var row=row(release(c,id,false,"E106"),ref);
        var prior=db.queryForList("""
            SELECT revision,status FROM dp.cycle_entry WHERE version_id=? AND source_ref=? ORDER BY revision DESC LIMIT 1
            """,id,ref);
        ensure(rev==(prior.isEmpty()?1:((Number)prior.getFirst().get("revision")).intValue()+1),"E107");
        ensure(prior.isEmpty() || "draft".equals(prior.getFirst().get("status")),"E106");
        var now=db.queryForObject("SELECT clock_timestamp()",java.time.OffsetDateTime.class);
        String cutoff=row.get("cutoff_at").asString();
        String status=body.get("action").asString().equals("draft")?"draft":
            now.isAfter(java.time.OffsetDateTime.parse(cutoff))?"late":"submitted";
        db.update("""
            INSERT INTO dp.cycle_entry(version_id,source_ref,revision,actor,note,status,recorded_at,request_id)
            VALUES(?,?,?,?,?,?,?,?)
            """,id,ref,rev,c.actor(),body.get("note").asString(),status,now,request);
        return JSON.createObjectNode().put("version_id",id.toString()).put("source_ref",ref).put("revision",rev)
            .put("status",status).put("recorded_at",now.toString()).put("cutoff_at",cutoff);
    }
}

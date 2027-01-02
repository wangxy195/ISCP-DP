package com.iscp.dp.workflow;

import java.time.*;
import java.util.*;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.*;

@Transactional
public abstract class PublishedController extends PlanningExportController {
    protected PublishedController(JdbcTemplate db,String feature,String prefix,String filters,String consumer,String fields) {
        super(db,feature,prefix,filters,consumer,fields);
    }

    protected record Release(ObjectNode event,JsonNode report,PlanningSource source) {}

    protected Release release(Context c,UUID id,boolean historical,String error) {
        var v=version(c,id);
        var event=event(id,null);
        ensure("CONFIRMED".equals(v.path("state").asString()) && event!=null,error);
        PlanningSource source=null;
        if (!historical) {
            long latest=db.queryForObject("SELECT max(generation) FROM dp.sale_event WHERE model=? AND region=?",
                Long.class,c.scope(),c.region());
            ensure(event.get("generation").asLong()==latest,"E105");
            try {
                source=new PlanningSource.Reader(db,c.scope()).get(c.region(),v.get("source_id").asString());
            } catch (NoSuchElementException ex) { throw new Denied(404,"Not Found"); }
            ensure(source.valid() && source.hash().equals(v.path("doc").get("source_hash").asString()),"E105");
        }
        var report=evidence(id,v.path("doc").get("report_id").asString());
        ensure(SnapshotDigest.digest(report).equals(event.path("payload").get("result_hash").asString()),"E105");
        return new Release(event,report,source);
    }

    protected JsonNode publishedRows(JsonNode rows,boolean historical,LocalDate day) { return content(rows); }

    protected abstract String publicationPath();

    @GetMapping("/{resource:matrix|paths|nodes|dictionary|policy|calendar|cycles|transitions|inheritance|submission-templates|comparison|change-chain|work-orders|order-balances|independent-candidates|sourcing-snapshots|lifecycle-snapshots|transaction-links|training-series|signal-snapshots|customer-forecasts|weighted-opportunities|bid-conversions|box-forecast-staging|largebid-factory-load}")
    public ResponseEntity<?> published(@PathVariable String resource,@RequestParam("scope_id") String scope,
            @RequestParam String region,@RequestParam("version_id") UUID version,
            @RequestHeader("X-Demo-Actor") String actor,@RequestParam(defaultValue="false") boolean historical,
            @RequestParam(value="effective_on",required=false) LocalDate day) {
        if (!resource.equals(publicationPath())) return ResponseEntity.notFound().build();
        return read(scope,region,actor,"GET.matrix",version.toString(),c -> {
            require(c.grant().metrics() && c.grant().children().isEmpty());
            var release=release(c,version,historical,"E106");
            var payload=release.event.get("payload");
            var consumed=db.queryForObject("""
                SELECT max(e.generation) FROM dp.sale_event e JOIN dp.sale_delivery d ON d.event_id=e.id
                WHERE e.model=? AND e.region=? AND d.target=? AND d.status='acked'
                """,Long.class,scope,c.region(),payload.get("consumer").asString());
            var output=JSON.createObjectNode().put("historical",historical);
            output.set("reference",payload);
            if (consumed==null) output.putNull("consumer_generation");
            else output.put("consumer_generation",consumed);
            output.set("rows",publishedRows(release.report.get("rows"),historical,day));
            if (prefix.equals("quality:")) output.set("blocked",release.report.get("blocked"));
            return output;
        });
    }

    protected JsonNode row(Release release,String ref) {
        var row=release.report.path("rows").valueStream().filter(r->ref.equals(r.path("source_ref").asString())).findFirst();
        ensure(row.isPresent(),"E102");
        return row.get();
    }

    protected boolean validCode(String value) {
        return value!=null && !value.isBlank() && value.strip().length()<=64;
    }

    protected ResponseEntity<?> invalid() {
        return ResponseEntity.status(422).body(Map.of("detail","Invalid fields"));
    }
}

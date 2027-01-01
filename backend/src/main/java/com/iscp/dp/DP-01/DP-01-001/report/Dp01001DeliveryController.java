package com.iscp.dp.dp01.dp01001.report;

import java.time.OffsetDateTime;
import java.util.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import tools.jackson.databind.json.JsonMapper;

@RestController
@Transactional
@RequestMapping("/api/dp/v1")
public class Dp01001DeliveryController extends Dp01001ReportSupport {
    public Dp01001DeliveryController(JdbcTemplate db,JsonMapper json) {
        super(db,json);
    }

    @GetMapping("/reports/delivery")
    public Object delivery(@RequestParam("scope_id") String scope,@RequestHeader("X-Demo-Actor") String actor,
            @RequestParam("event_id") UUID event,@RequestParam(value="as_at",required=false) OffsetDateTime at,
            @RequestParam(defaultValue="") String target) {
        access(scope,actor);
        var publication=one(db.queryForList("""
            SELECT generation,published_at,coalesce(?::timestamptz,clock_timestamp()) AS cutoff
            FROM dp.mapping_publication WHERE model=? AND event_id=?
            """,at,scope,event));
        var cutoff=(java.sql.Timestamp)publication.get("cutoff");
        var published=(java.sql.Timestamp)publication.get("published_at");
        if (cutoff.before(published)) throw new Fault(404,"Not Found");
        var rows=db.query("""
            SELECT to_jsonb(t)::text FROM (
              SELECT o.event_id,o.target,?::int AS generation,coalesce(l.status,'pending') AS status,
                  coalesce(l.seq,0) AS seq,coalesce(l.attempts,0) AS attempts,l.sent_at,l.last_error,l.ack_ref,
                  l.actor,l.observed_at,CASE WHEN l.ack_ref IS NOT NULL THEN l.observed_at END AS acked_at,
                  l.ack_ref IS NOT NULL AND (l.sent_at IS NULL OR l.observed_at<l.sent_at) AS anomaly,
                  trunc(extract(epoch FROM (CASE WHEN l.ack_ref IS NOT NULL THEN l.observed_at
                      ELSE ?::timestamptz END-?::timestamptz)))::bigint AS seconds
              FROM dp.mapping_outbox o LEFT JOIN LATERAL (
                SELECT * FROM dp.delivery_log WHERE event_id=o.event_id AND target=o.target AND observed_at<=?
                ORDER BY seq DESC LIMIT 1
              ) l ON true WHERE o.event_id=?
            ) t ORDER BY array_position(ARRAY['suspended','failed','queued','pending','acked'],t.status),t.seconds DESC
            """,(rs,i)->json.readTree(rs.getString(1)),publication.get("generation"),cutoff,published,cutoff,event);
        var selected=rows.stream().filter(r->target.isEmpty() || target.equals(r.path("target").asString())).toList();
        var log=db.query("""
            SELECT to_jsonb(t)::text FROM (
                SELECT target,actor,seq,status,observed_at,last_error FROM dp.delivery_log
                WHERE event_id=? AND observed_at<=? AND (?='' OR target=?) ORDER BY observed_at,seq
            ) t
            """,(rs,i)->json.readTree(rs.getString(1)),event,cutoff,target,target);
        var filters=Map.of("event_id",event,"target",target,"as_at",cutoff.toInstant());
        var output=snapshot(actor,scope,"delivery",filters,selected,false);
        output.putAll(Map.of("published_at",published.toInstant(),"total",rows.size(),"log",log,
            "acked",rows.stream().filter(r->r.hasNonNull("ack_ref")).count()));
        return output;
    }

    @PostMapping("/events/{event}/{target}/{operation}")
    public Object dispatch(@RequestParam("scope_id") String scope,@RequestHeader("X-Demo-Actor") String actor,
            @PathVariable UUID event,@PathVariable String target,@PathVariable String operation,@RequestParam int seq) {
        if (!access(scope,actor).publisher()) throw new Fault(403,"E108");
        if (!Set.of("retry","simulate-ack","simulate-timeout").contains(operation)
                || target.isBlank() || target.length()>64) throw new Fault(422,"Invalid operation");
        var out=one(db.queryForList("""
            SELECT o.status,p.task_id FROM dp.mapping_outbox o JOIN dp.mapping_publication p USING(event_id)
            WHERE p.model=? AND o.event_id=? AND o.target=? FOR UPDATE OF o
            """,scope,event,target));
        var logs=db.queryForList("SELECT * FROM dp.delivery_log WHERE event_id=? AND target=? ORDER BY seq DESC LIMIT 1",event,target);
        var last=logs.isEmpty()?Map.<String,Object>of("seq",0,"attempts",0):logs.getFirst();
        boolean ack=operation.equals("simulate-ack");
        if (ack && "acked".equals(out.get("status"))) return last;
        boolean retry=operation.equals("retry");
        if (((Number)last.get("seq")).intValue()!=seq ||
                !(retry?Set.of("failed","suspended"):Set.of("pending","queued")).contains(out.get("status")))
            throw new Fault(409,Map.of("code","E107"));
        int attempts=((Number)last.get("attempts")).intValue();
        Object sent=last.get("sent_at"),error=last.get("last_error"),receipt=null;
        String status="queued";
        if (!retry) {
            attempts++;
            sent=db.queryForObject("SELECT clock_timestamp()",OffsetDateTime.class);
            db.update("INSERT INTO dp.consumer_receipt(event_id,target) VALUES(?,?) ON CONFLICT DO NOTHING",event,target);
            if (ack) {
                receipt=db.queryForObject("SELECT ack_ref FROM dp.consumer_receipt WHERE event_id=? AND target=?",UUID.class,event,target);
                status="acked";
                error=null;
            } else {
                status=attempts>=3?"suspended":"failed";
                error="回执超时";
                if (attempts>=3 && out.get("task_id")!=null)
                    db.update("INSERT INTO dp.mapping_notice(task_id,kind,recipient) VALUES(?,?,'publisher') ON CONFLICT DO NOTHING",
                        out.get("task_id"),"delivery."+target);
            }
        }
        db.update("UPDATE dp.mapping_outbox SET status=? WHERE event_id=? AND target=?",status,event,target);
        return db.queryForMap("""
            INSERT INTO dp.delivery_log(event_id,target,seq,actor,status,attempts,sent_at,last_error,ack_ref)
            VALUES(?,?,?,?,?,?,?,?,?) RETURNING *
            """,event,target,seq+1,actor,status,attempts,sent,error,receipt);
    }
}

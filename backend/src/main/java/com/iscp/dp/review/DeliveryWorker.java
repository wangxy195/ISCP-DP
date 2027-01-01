package com.iscp.dp.review;

import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/** Only acknowledge synthetic local targets. No external delivery is performed. */
@Component
@EnableScheduling
class DeliveryWorker {
    private final JdbcTemplate db;
    DeliveryWorker(JdbcTemplate db) { this.db=db; }

    @Scheduled(fixedDelay=1000)
    @Transactional
    public void acknowledgeMocks() {
        db.update("""
            WITH candidates AS (
              SELECT event_id,target FROM dp.delivery
              WHERE ack_at IS NULL AND attempt<5 AND target IN ('mock-a','mock-b')
                AND (lease_until IS NULL OR lease_until<now())
              ORDER BY attempt,event_id,target LIMIT 10 FOR UPDATE SKIP LOCKED
            )
            UPDATE dp.delivery d SET attempt=attempt+1,lease_id=?,lease_until=now(),ack_at=now()
            FROM candidates c WHERE d.event_id=c.event_id AND d.target=c.target
            """, UUID.randomUUID());
    }
}

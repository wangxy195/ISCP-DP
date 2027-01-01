package com.iscp.dp.workflow;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

@Component
public class ReviewReminderWorker {
    private final JdbcTemplate db;

    public ReviewReminderWorker(JdbcTemplate db) {
        this.db=db;
    }

    @Transactional
    @Scheduled(fixedDelayString="${dp.reminder.interval-ms:60000}")
    public void remind() {
        db.update("""
            INSERT INTO dp.sale_notice(task,kind)
            SELECT doc->'task'->>'id',
                   CASE WHEN (doc->'task'->>'due')::timestamptz<=now() THEN 'late' ELSE 'soon' END
            FROM dp.sale_version WHERE state='REVIEW' AND (doc->'task'->>'remind')::timestamptz<=now()
            ON CONFLICT DO NOTHING
            """);
    }
}

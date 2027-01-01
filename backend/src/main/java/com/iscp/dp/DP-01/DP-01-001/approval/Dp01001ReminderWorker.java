package com.iscp.dp.dp01.dp01001.approval;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

@Component
public class Dp01001ReminderWorker {
    private final JdbcTemplate db;

    public Dp01001ReminderWorker(JdbcTemplate db) {
        this.db=db;
    }

    @Transactional
    @Scheduled(fixedDelay=60000)
    public void remind() {
        db.update("""
            WITH tasks AS (
                SELECT id,coalesce(nullif(owner_name,''),'reviewer-group') AS recipient,due_at<=now() AS late
                FROM dp.mapping_task WHERE status IN ('waiting','claimed') AND remind_at<=now()
                FOR UPDATE SKIP LOCKED
            )
            INSERT INTO dp.mapping_notice(task_id,kind,recipient)
            SELECT id,CASE WHEN late THEN 'overdue' ELSE 'due-soon' END,recipient FROM tasks
            UNION ALL SELECT id,'overdue','review-lead' FROM tasks WHERE late
            ON CONFLICT DO NOTHING
            """);
    }
}

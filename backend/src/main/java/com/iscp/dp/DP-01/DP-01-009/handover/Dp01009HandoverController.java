package com.iscp.dp.dp01.dp01009.handover;

import com.iscp.dp.workflow.PlanningExportController;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/dp/v1/features/dp01009")
public class Dp01009HandoverController extends PlanningExportController {
    public Dp01009HandoverController(JdbcTemplate db) {
        super(db, "DP-01-009", "handover:", "post=PLAN",
            "DP-13-001", "person post data_scope outgoing successor handover_at");
    }

    @Override
    protected String differenceColumns() {
        return "source_ref day person post data_scope group outgoing successor handover_at result_value grants tasks signed_by snapshot previous reason code source_id orphan";
    }
}

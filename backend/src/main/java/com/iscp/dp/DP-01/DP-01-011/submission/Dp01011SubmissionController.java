package com.iscp.dp.dp01.dp01011.submission;

import com.iscp.dp.workflow.PlanningExportController;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/dp/v1/features/dp01011")
public class Dp01011SubmissionController extends PlanningExportController {
    public Dp01011SubmissionController(JdbcTemplate db) {
        super(db, "DP-01-011", "submission:", "cycle_id=2027-04 level_id=MODEL responsibility=E1",
            "DP-13-001", "cycle_id level_id responsibility plan_level submit_level child_count submitter auditor mode");
    }

    @Override
    protected String differenceColumns() {
        return "source_ref day cycle_id submit_level responsibility plan_level child_count customer machine configs submitter auditor mode unit batch segment source_id snapshot result_value previous reason code conflict merged_into escalate_to raw";
    }
}

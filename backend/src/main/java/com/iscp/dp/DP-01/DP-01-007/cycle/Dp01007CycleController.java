package com.iscp.dp.dp01.dp01007.cycle;

import com.iscp.dp.workflow.PlanningExportController;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/dp/v1/features/dp01007")
public class Dp01007CycleController extends PlanningExportController {
    public Dp01007CycleController(JdbcTemplate db) {
        super(db, "DP-01-007", "cycle:", "bu=MBG cycle_id=2027-04 stage=销售申报",
            "DP-01-011", "bu cycle_id stage cutoff lock review");
    }

    @Override
    protected String differenceColumns() {
        return "source_ref day bu cycle_id stage zone segment cutoff_at lock_at review_at shifted_days result_value source_id snapshot previous reason code status overdue recorded_at raw";
    }
}

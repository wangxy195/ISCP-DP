package com.iscp.dp.dp01.dp01007.cycle;

import com.iscp.dp.workflow.PlanningCommandController;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/dp/v1/features/dp01007")
public class Dp01007CycleController extends PlanningCommandController {
    public Dp01007CycleController(JdbcTemplate db) {
        super(db, "DP-01-007", "cycle:", "bu=MBG cycle_id=2027-04 stage=销售申报",
            "DP-01-011", "bu cycle_id stage cutoff lock review");
    }
}

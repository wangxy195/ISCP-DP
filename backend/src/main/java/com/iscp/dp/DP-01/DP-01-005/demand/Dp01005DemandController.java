package com.iscp.dp.dp01.dp01005.demand;

import com.iscp.dp.workflow.PlanningCommandController;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/dp/v1/features/dp01005")
public class Dp01005DemandController extends PlanningCommandController {
    public Dp01005DemandController(JdbcTemplate db) {
        super(db, "DP-01-005", "demand:", "origin=PLAN demand_type unit=箱 measure_kind",
            "DP-07-007", "origin demand_type unit quantity units_per_box measure_kind included parent_ref");
    }
}

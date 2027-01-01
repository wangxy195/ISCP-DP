package com.iscp.dp.dp01.dp01012.calendar;

import com.iscp.dp.workflow.PlanningCommandController;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/dp/v1/features/dp01012")
public class Dp01012CalendarController extends PlanningCommandController {
    public Dp01012CalendarController(JdbcTemplate db) {
        super(db, "DP-01-012", "calendar:", "bu=MBG mfg_week=2027-W13 fiscal_month=2027-03 location",
            "DP-05-002", "bu mfg_week fiscal_month days_a days_b week_qty location");
    }
}

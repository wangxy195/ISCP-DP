package com.iscp.dp.dp01.dp01012.calendar;

import com.iscp.dp.workflow.CheckController;
import tools.jackson.databind.node.*;
import tools.jackson.databind.JsonNode;
import java.util.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/dp/v1/features/dp01012")
public class Dp01012CalendarController extends CheckController {
    public Dp01012CalendarController(JdbcTemplate db) {
        super(db, "DP-01-012", "calendar:", "bu=MBG mfg_week=2027-W13 fiscal_month=2027-03 location",
            "DP-05-002", "bu mfg_week fiscal_month days_a days_b week_qty location",
            "ROL-01", "月切片", Dp01012CalendarRules::new);
    }

    @Override
    protected String differenceColumns() {
        return "source_ref day bu location zone mfg_week fiscal_month week_qty fiscal_slice result_value days source_id snapshot previous previous_source reason code unassigned manual raw";
    }

    @Override
    protected String publicationPath() { return "calendar"; }

    @Override
    protected JsonNode content(JsonNode rows) {
        return selectFields(rows,"source_ref day bu location zone mfg_week fiscal_month week_qty fiscal_slice result_value days source_id snapshot");
    }
}

package com.iscp.dp.dp01.dp01012.calendar;

import com.iscp.dp.access.EvidenceController;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/dp/v1/features/dp01012")
public class Dp01012CalendarController extends EvidenceController {
    public Dp01012CalendarController(JdbcTemplate db) {
        super(db, "DP-01-012", "calendar:");
    }
}

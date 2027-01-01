package com.iscp.dp.dp01.dp01009.handover;

import com.iscp.dp.workflow.RecordsController;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/dp/v1/features/dp01009")
public class Dp01009HandoverController extends RecordsController {
    public Dp01009HandoverController(JdbcTemplate db) {
        super(db, "DP-01-009", "handover:", "post=PLAN");
    }
}

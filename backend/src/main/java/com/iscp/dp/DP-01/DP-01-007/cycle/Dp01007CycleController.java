package com.iscp.dp.dp01.dp01007.cycle;

import com.iscp.dp.access.EvidenceController;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/dp/v1/features/dp01007")
public class Dp01007CycleController extends EvidenceController {
    public Dp01007CycleController(JdbcTemplate db) {
        super(db, "DP-01-007", "cycle:");
    }
}

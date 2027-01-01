package com.iscp.dp.dp09.dp09001.comparison;

import com.iscp.dp.access.EvidenceController;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/dp/v1/features/dp09001")
public class Dp09001ComparisonController extends EvidenceController {
    public Dp09001ComparisonController(JdbcTemplate db) {
        super(db, "DP-09-001", "comparison:");
    }
}

package com.iscp.dp.dp01.dp01005.demand;

import com.iscp.dp.access.RegionController;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/dp/v1/features/dp01005")
public class Dp01005DemandController extends RegionController {
    public Dp01005DemandController(JdbcTemplate db) {
        super(db, "DP-01-005", "demand:");
    }
}

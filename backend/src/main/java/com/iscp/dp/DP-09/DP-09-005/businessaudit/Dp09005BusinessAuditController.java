package com.iscp.dp.dp09.dp09005.businessaudit;

import com.iscp.dp.access.RegionController;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/dp/v1/features/dp09005")
public class Dp09005BusinessAuditController extends RegionController {
    public Dp09005BusinessAuditController(JdbcTemplate db) {
        super(db, "DP-09-005", "audit:");
    }
}

package com.iscp.dp.dp01.dp01013.template;

import com.iscp.dp.access.EvidenceController;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/dp/v1/features/dp01013")
public class Dp01013TemplatesController extends EvidenceController {
    public Dp01013TemplatesController(JdbcTemplate db) {
        super(db, "DP-01-013", "template:");
    }
}

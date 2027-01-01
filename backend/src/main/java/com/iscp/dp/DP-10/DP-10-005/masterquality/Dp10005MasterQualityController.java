package com.iscp.dp.dp10.dp10005.masterquality;

import com.iscp.dp.workflow.RecordsController;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/dp/v1/features/dp10005")
public class Dp10005MasterQualityController extends RecordsController {
    public Dp10005MasterQualityController(JdbcTemplate db) {
        super(db, "DP-10-005", "quality:", "master_version=V08 object_id=PLAN validity=APR");
    }
}

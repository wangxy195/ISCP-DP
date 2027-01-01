package com.iscp.dp.dp01.dp01008.freeze;

import com.iscp.dp.workflow.RecordsController;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/dp/v1/features/dp01008")
public class Dp01008FreezeController extends RecordsController {
    public Dp01008FreezeController(JdbcTemplate db) {
        super(db, "DP-01-008", "freeze:", "version_type=工作版 bucket=B03 role=销售");
    }
}

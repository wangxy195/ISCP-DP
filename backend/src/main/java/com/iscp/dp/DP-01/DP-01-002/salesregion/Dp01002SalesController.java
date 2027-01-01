package com.iscp.dp.dp01.dp01002.salesregion;

import com.iscp.dp.workflow.RecordsController;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/dp/v1/features/dp01002")
public class Dp01002SalesController extends RecordsController {
    public Dp01002SalesController(JdbcTemplate db) {
        super(db, "DP-01-002", "", "sku");
    }
}

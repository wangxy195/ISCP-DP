package com.iscp.dp.dp01.dp01004.customer;

import com.iscp.dp.access.RegionController;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/dp/v1/features/dp01004")
public class Dp01004CustomersController extends RegionController {
    public Dp01004CustomersController(JdbcTemplate db) {
        super(db, "DP-01-004", "customer:");
    }
}

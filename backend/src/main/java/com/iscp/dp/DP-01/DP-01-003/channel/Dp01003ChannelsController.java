package com.iscp.dp.dp01.dp01003.channel;

import com.iscp.dp.workflow.RecordsController;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/dp/v1/features/dp01003")
public class Dp01003ChannelsController extends RecordsController {
    public Dp01003ChannelsController(JdbcTemplate db) {
        super(db, "DP-01-003", "channel:", "channel_id transaction_line");
    }
}

package com.iscp.dp.dp01.dp01003.channel;

import com.iscp.dp.workflow.PlanningExportController;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/dp/v1/features/dp01003")
public class Dp01003ChannelsController extends PlanningExportController {
    public Dp01003ChannelsController(JdbcTemplate db) {
        super(db, "DP-01-003", "channel:", "channel_id transaction_line",
            "DP-13-001", "transaction_line channel_key day_key store_id transaction_type channel_id ticket_id original_line original_version");
    }

    @Override
    protected String differenceColumns() {
        return "day ticket_id transaction_line store_id transaction_type channel_id previous result_value reason source_ref source_id original_version original_line path";
    }
}

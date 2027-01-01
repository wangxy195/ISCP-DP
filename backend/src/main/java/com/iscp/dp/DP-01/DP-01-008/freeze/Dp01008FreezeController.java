package com.iscp.dp.dp01.dp01008.freeze;

import com.iscp.dp.workflow.PlanningExportController;
import com.iscp.dp.workflow.PlanningSource;
import java.util.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/dp/v1/features/dp01008")
public class Dp01008FreezeController extends PlanningExportController {
    public Dp01008FreezeController(JdbcTemplate db) {
        super(db, "DP-01-008", "freeze:", "version_type=工作版 bucket=B03 role=销售",
            "DP-05-004", "version_type bucket role ordinal frozen applicant object_id quantity expires_at");
    }

    @Override
    protected void window(JsonNode evidence) {
        var now=db.queryForObject("SELECT clock_timestamp()",java.time.OffsetDateTime.class);
        for (var row:evidence.get("rows")) {
            if (!row.hasNonNull("exception")) continue;
            var expiry=java.time.OffsetDateTime.parse(row.path("exception").path("expires_at").asString());
            ensure(expiry.isAfter(now),"E105");
        }
    }

    @Override
    protected String differenceColumns() {
        return "source_ref day version_type bucket role applicant ordinal frozen first_open freeze_band result_value restricted reason actions exception unit batch segment snapshot source_id previous code raw";
    }
}

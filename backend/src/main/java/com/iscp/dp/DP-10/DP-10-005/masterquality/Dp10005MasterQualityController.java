package com.iscp.dp.dp10.dp10005.masterquality;

import com.iscp.dp.workflow.CheckController;
import com.iscp.dp.workflow.PlanningSource;
import java.util.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/dp/v1/features/dp10005")
public class Dp10005MasterQualityController extends CheckController {
    public Dp10005MasterQualityController(JdbcTemplate db) {
        super(db, "DP-10-005", "quality:", "master_version=V08 object_id=PLAN validity=APR",
            "DP-09-002", "master_version object_id validity expected unique_valid missing",
            "MD-01", "覆盖率", Dp10005MasterQualityRules::new);
    }

    @Override
    protected tools.jackson.databind.JsonNode content(tools.jackson.databind.JsonNode rows) {
        return selectFields(rows,"source_ref day master_version object_id validity expected_count validity_count missing_count multiple_count result_value blocked owner source_id master_snapshot cutoff tickets");
    }

    @Override
    protected String differenceColumns() {
        return "source_ref day master_version object_id validity expected_count validity_count missing_count multiple_count result_value blocked owner source_id master_snapshot cutoff tickets missing_keys multiple_keys reason code";
    }

    @Override
    protected String publicationPath() { return "work-orders"; }
}

package com.iscp.dp.dp01.dp01005.demand;

import com.iscp.dp.workflow.CheckController;
import tools.jackson.databind.node.*;
import tools.jackson.databind.JsonNode;
import java.util.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/dp/v1/features/dp01005")
public class Dp01005DemandController extends CheckController {
    public Dp01005DemandController(JdbcTemplate db) {
        super(db, "DP-01-005", "demand:", "origin=PLAN demand_type unit=箱 measure_kind",
            "DP-07-007", "origin demand_type unit quantity units_per_box measure_kind included parent_ref",
            "DICT-01", "折算件数", Dp01005DemandRules::new);
    }

    @Override
    protected String differenceColumns() {
        return "source_ref day origin demand_type unit quantity factor base_unit measure_kind result_value included parent_ref contribution order_quantity snapshot previous reason code source_id conversion";
    }

    @Override
    protected String publicationPath() { return "dictionary"; }

    @Override
    protected JsonNode content(JsonNode rows) {
        return selectFields(rows,"source_ref day origin demand_type unit quantity factor base_unit measure_kind result_value included parent_ref contribution order_quantity snapshot");
    }
}

package com.iscp.dp.dp01.dp01013.template;

import com.iscp.dp.workflow.PlanningExportController;
import com.iscp.dp.workflow.PlanningSource;
import java.util.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/dp/v1/features/dp01013")
public class Dp01013TemplatesController extends PlanningExportController {
    public Dp01013TemplatesController(JdbcTemplate db) {
        super(db, "DP-01-013", "template:", "bu=MBG template_id=STANDARD rule_item=WINDOW",
            "DP-01-011", "bu template_id rule_item default_window bu_window category_window valid_from valid_to");
    }

    @Override
    protected void validateReview(PlanningSource s,JsonNode report,Set<String> eligible) {
        if (report.path("requires_mbg").asBoolean(false))
            ensure(s.config().path("mbg_reviewers").valueStream().anyMatch(v->eligible.contains(v.asString())),
                "E106","field","mbg_confirm");
    }

    @Override
    protected void validateConfirmation(PlanningSource s,JsonNode report,ObjectNode task,String user,ObjectNode b,int rev) {
        if (!report.path("requires_mbg").asBoolean(false)) return;
        ensure(s.config().path("mbg_reviewers").valueStream().anyMatch(v->user.equals(v.asString())),"E101","field","mbg_confirm");
        ensure(b.get("mbg_confirm").asBoolean(),"E102","field","mbg_confirm");
        task.putObject("mbg_confirmation").put("actor",user).put("report_id",b.get("report_id").asString()).put("rev",rev);
    }

    @Override
    protected String differenceColumns() {
        return "source_ref day bu template_id rule_item product_line mode valid_from valid_to segment default_window bu_window category_window override_ref result_value trail requires_mbg unit batch source_id snapshot previous reason code conflict raw";
    }
}

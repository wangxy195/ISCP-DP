package com.iscp.dp.dp01.dp01013.template;

import com.iscp.dp.workflow.CheckController;
import com.iscp.dp.workflow.PlanningSource;
import java.util.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/dp/v1/features/dp01013")
public class Dp01013TemplatesController extends CheckController {
    public Dp01013TemplatesController(JdbcTemplate db) {
        super(db, "DP-01-013", "template:", "bu=MBG template_id=STANDARD rule_item=WINDOW",
            "DP-01-011", "bu template_id rule_item default_window bu_window category_window valid_from valid_to",
            "TPL-01", "生效窗", Dp01013TemplatesRules::new);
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

    @Override
    protected String publicationPath() { return "inheritance"; }

    @Override
    protected JsonNode content(JsonNode rows) {
        return selectFields(rows,"source_ref day bu template_id rule_item product_line mode valid_from valid_to segment default_window bu_window category_window override_ref result_value trail requires_mbg unit batch source_id snapshot");
    }

    @Override
    protected JsonNode publishedRows(JsonNode rows,boolean historical,java.time.LocalDate day) {
        if (day==null) return content(rows);
        var selected=new LinkedHashMap<List<String>,ObjectNode>();
        for (var row:content(rows)) {
            if (day.toString().compareTo(row.get("valid_from").asString())<0
                    || day.toString().compareTo(row.get("valid_to").asString())>=0) continue;
            var item=selected.computeIfAbsent(key(row,"bu template_id rule_item"),k->(ObjectNode)row);
            if (!item.has("source_refs")) item.putArray("source_refs");
            ((ArrayNode)item.get("source_refs")).add(row.get("source_ref"));
        }
        return JSON.valueToTree(selected.values());
    }
}

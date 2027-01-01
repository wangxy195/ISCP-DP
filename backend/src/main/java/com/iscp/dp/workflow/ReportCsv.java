package com.iscp.dp.workflow;

import java.nio.charset.StandardCharsets;
import java.util.*;
import tools.jackson.databind.JsonNode;

public final class ReportCsv {
    private static String cell(String value) {
        String stripped=value.stripLeading();
        boolean protect=(!stripped.isEmpty() && "=+-@".indexOf(stripped.charAt(0))>=0)
            || (!value.isEmpty() && "\t\r\n".indexOf(value.charAt(0))>=0);
        return "\""+(protect?"'":"")+value.replace("\"","\"\"")+"\"";
    }

    public static byte[] render(JsonNode rows,List<String> fields) {
        StringBuilder csv=new StringBuilder("\ufeff");
        csv.append(String.join(",",fields.stream().map(ReportCsv::cell).toList())).append("\r\n");
        for (var row:rows) {
            var cells=new StringJoiner(",");
            for (String key:fields) {
                var value=row.path(key);
                cells.add(cell(value.isContainer()?value.toString():value.asString("")));
            }
            csv.append(cells).append("\r\n");
        }
        return csv.toString().getBytes(StandardCharsets.UTF_8);
    }

}

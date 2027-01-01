package com.iscp.dp.dp01.dp01001.mapping;

import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.ArrayNode;
import tools.jackson.databind.node.ObjectNode;

public final class Dp01001MappingRules {
    public static class Rejection extends RuntimeException {
        public final Map<String,Object> detail=new LinkedHashMap<>();
        public final int status;
        Rejection(String code,Object... fields) {
            status=switch(code) {
                case "E107","E109","E110" -> 409;
                default -> 422;
            };
            detail.put("code",code);
            for (int i=0;i<fields.length;i+=2) detail.put((String)fields[i],fields[i+1]);
        }
    }

    static String field(JsonNode input,String key,int limit) {
        if (!input.path(key).isString()) throw new Rejection("E102","field",key);
        String value=input.path(key).asString().strip();
        if (value.isEmpty() || value.length()>limit) throw new Rejection("E102","field",key);
        return value;
    }

    static String day(JsonNode input,String key) {
        try {
            return LocalDate.parse(field(input,key,10)).toString();
        } catch (DateTimeParseException ex) {
            throw new Rejection("E102","field",key);
        }
    }

    static List<ObjectNode> split(ObjectNode old,JsonNode parents,ObjectNode input) {
        String day=input.path("effective_date").asString();
        String target=input.path("target_mtm").asString();
        String start=old.path("valid_from").asString(),end=old.path("valid_to").asString();
        if (day.compareTo(start)<0 || day.compareTo(end)>=0) throw new Rejection("E102","day",day);
        if (target.equals(old.path("mtm").asString())) return List.of(old);
        var node=parents.path(target);
        if (node.path("family").asString("").isBlank() || node.path("model_code").asString("").isBlank()
                || node.path("start").asString().compareTo(day)>0)
            throw new Rejection("E101","mtm",target,"day",day);
        String until=node.path("end").asString();
        if (until.compareTo(end)<0) throw new Rejection("E101","mtm",target,"day",until.compareTo(day)>0?until:day);
        var after=old.deepCopy().put("mtm",target).put("valid_from",day).put("reason",input.path("reason").asString());
        if (day.equals(start)) return List.of(after);
        return List.of(old.deepCopy().put("valid_to",day),after.put("path_id",old.path("sku").asString()+"@"+day));
    }

    record Edge(String from,String to,String start,String end) {}
    static void normalize(ArrayNode links) {
        if (links.size()>200) throw new Rejection("E102");
        for (var value:links) {
            if (!(value instanceof ObjectNode item) || item.size()!=5) throw new Rejection("E102");
            for (String k:List.of("from_sku","to_sku","approval_ref"))
                item.put(k,field(item,k,k.equals("approval_ref")?128:64));
            for (String k:List.of("valid_from","valid_to")) item.put(k,day(item,k));
        }
    }

    public static void validate(ArrayNode links,JsonNode skus) {
        var edges=new ArrayList<Edge>();
        var days=new TreeSet<String>();
        for (var item:links) {
            var e=new Edge(item.path("from_sku").asString(),item.path("to_sku").asString(),
                item.path("valid_from").asString(),item.path("valid_to").asString());
            if (e.start.compareTo(e.end)>=0) throw new Rejection("E102","day",e.start);
            for (String sku:List.of(e.from,e.to)) {
                var range=skus.path(sku);
                if (range.isMissingNode() || e.start.compareTo(range.path(0).asString())<0)
                    throw new Rejection("E101","sku",sku,"day",e.start);
                if (e.end.compareTo(range.path(1).asString())>0)
                    throw new Rejection("E101","sku",sku,"day",range.path(1).asString());
            }
            edges.add(e);
            days.add(e.start);
        }
        // A new conflict can only appear when an edge becomes effective.
        for (String day:days) {
            Map<String,Map<String,String>> graph=new LinkedHashMap<>();
            for (Edge e:edges) {
                if (day.compareTo(e.start)<0 || day.compareTo(e.end)>=0) continue;
                String previous=graph.computeIfAbsent(e.from,k -> new LinkedHashMap<>()).put(e.to,e.end);
                if (previous!=null) throw new Rejection("E106","chain",List.of(e.from,e.to),"kind","duplicate",
                    "start",day,"end",previous.compareTo(e.end)<0?previous:e.end);
            }
            Set<String> done=new HashSet<>();
            for (String node:graph.keySet()) visit(graph,node,day,new ArrayList<>(),done);
        }
    }

    private static void visit(Map<String,Map<String,String>> graph,String node,String day,
                              List<String> stack,Set<String> done) {
        if (done.contains(node)) return;
        int pos=stack.indexOf(node);
        if (pos>=0) {
            var chain=new ArrayList<>(stack.subList(pos,stack.size()));
            chain.add(node);
            var ends=new ArrayList<String>();
            for (int i=1;i<chain.size();i++) ends.add(graph.get(chain.get(i-1)).get(chain.get(i)));
            throw new Rejection("E106","chain",chain,"kind","cycle","start",day,"end",Collections.min(ends));
        }
        stack.add(node);
        for (String child:graph.getOrDefault(node,Map.of()).keySet()) visit(graph,child,day,stack,done);
        stack.removeLast();
        done.add(node);
    }
}

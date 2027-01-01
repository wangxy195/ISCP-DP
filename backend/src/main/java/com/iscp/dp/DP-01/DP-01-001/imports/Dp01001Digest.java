package com.iscp.dp.dp01.dp01001.imports;

import java.nio.charset.StandardCharsets;
import java.security.*;
import java.util.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Preserve the sorted, ASCII-escaped snapshot representation used by existing batches. */
public final class Dp01001Digest {
    private static final JsonMapper JSON=JsonMapper.builder().build();

    public static String hash(byte[] bytes) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    public static String digest(Object... values) {
        StringBuilder data=new StringBuilder();
        append(data,JSON.valueToTree(values));
        return hash(data.toString().getBytes(StandardCharsets.UTF_8));
    }

    private static void append(StringBuilder data,JsonNode value) {
        if (value.isObject()) {
            data.append('{');
            boolean first=true;
            for (String key:new TreeSet<>(value.propertyNames())) {
                if (!first) data.append(", ");
                first=false;
                string(data,key);
                data.append(": ");
                append(data,value.get(key));
            }
            data.append('}');
        } else if (value.isArray()) {
            data.append('[');
            for (int i=0;i<value.size();i++) {
                if (i>0) data.append(", ");
                append(data,value.get(i));
            }
            data.append(']');
        } else if (value.isString()) string(data,value.asString());
        else data.append(value.toString());
    }

    private static void string(StringBuilder data,String text) {
        data.append('"');
        for (int i=0;i<text.length();i++) {
            char ch=text.charAt(i);
            switch(ch) {
                case '\n' -> data.append("\\n");
                case '\r' -> data.append("\\r");
                case '\t' -> data.append("\\t");
                case '\b' -> data.append("\\b");
                case '\f' -> data.append("\\f");
                case '"','\\' -> data.append('\\').append(ch);
                default -> {
                    if (ch<32 || ch>=127) data.append("\\u").append(HexFormat.of().toHexDigits(ch));
                    else data.append(ch);
                }
            }
        }
        data.append('"');
    }
}

package com.iscp.dp.dp01.dp01001.imports;

import java.nio.ByteBuffer;
import java.nio.charset.*;
import java.util.*;

/** Strict UTF-8 with optional BOM. Keep physical line numbers for quoted multiline fields. */
final class Dp01001CsvReader {
    private final String text;
    private int offset;
    int line=1;

    Dp01001CsvReader(byte[] raw) throws CharacterCodingException {
        text=StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(raw)).toString();
        offset=text.startsWith("\ufeff")?1:0;
    }

    List<String> next() {
        if (offset>=text.length()) return null;
        var cells=new ArrayList<String>();
        var field=new StringBuilder();
        boolean quoted=false,closed=false;
        while (offset<text.length()) {
            char ch=text.charAt(offset++);
            if (ch=='\n' || ch=='\r') {
                boolean crlf=ch=='\r' && offset<text.length() && text.charAt(offset)=='\n';
                if (crlf) offset++;
                line++;
                if (!quoted) {
                    if (!cells.isEmpty() || !field.isEmpty() || closed) cells.add(field.toString());
                    return cells;
                }
                field.append(ch);
                if (crlf) field.append('\n');
            } else if (quoted) {
                if (ch=='"') {
                    if (offset<text.length() && text.charAt(offset)=='"') {
                        field.append('"');
                        offset++;
                    } else {
                        quoted=false;
                        closed=true;
                    }
                } else field.append(ch);
            } else if (ch==',') {
                cells.add(field.toString());
                field.setLength(0);
                closed=false;
            } else if (closed) throw new IllegalArgumentException("Unexpected text after closing quote");
            else if (ch=='"' && field.isEmpty()) quoted=true;
            else field.append(ch);
            if (field.length()>131072) throw new IllegalArgumentException("Field too long");
        }
        if (quoted) throw new IllegalArgumentException("Unterminated field");
        cells.add(field.toString());
        return cells;
    }
}

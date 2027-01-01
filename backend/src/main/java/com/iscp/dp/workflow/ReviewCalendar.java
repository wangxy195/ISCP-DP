package com.iscp.dp.workflow;

import java.time.*;

public final class ReviewCalendar {
    public static ZonedDateTime deadline(ZonedDateTime now,int hours) {
        Duration remaining=Duration.ofHours(hours);
        while (!remaining.isZero()) {
            var start=now.with(LocalTime.of(9,0));
            var end=start.plusHours(8);
            if (now.getDayOfWeek().getValue()>5 || !now.isBefore(end)) {
                now=start.plusDays(1);
                continue;
            }
            if (now.isBefore(start)) now=start;
            var span=Duration.between(now,end);
            if (span.compareTo(remaining)>0) span=remaining;
            now=now.plus(span);
            remaining=remaining.minus(span);
        }
        return now;
    }

}

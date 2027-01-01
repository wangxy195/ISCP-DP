package com.iscp.dp.integration;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/** Local compatibility boundary for workflows still implemented by the S01/S02 rule engine. */
@RestController
class PlanningRulesAdapter {
    private final HttpClient client=HttpClient.newBuilder().version(HttpClient.Version.HTTP_1_1)
            .connectTimeout(Duration.ofSeconds(3)).followRedirects(HttpClient.Redirect.NEVER).build();
    private final String origin;
    private static final List<String> REQUEST_HEADERS=List.of(
            "Content-Type","X-Demo-Actor","If-Match","Idempotency-Key","X-Request-ID");
    private static final List<String> RESPONSE_HEADERS=List.of(
            "Content-Type","Content-Disposition","Cache-Control","X-Request-ID","Retry-After","ETag");

    PlanningRulesAdapter(@Value("${dp.rules.port:18081}") int port) {
        origin="http://127.0.0.1:"+port;
    }

    @RequestMapping("/api/dp/v1/features/**")
    void handle(HttpServletRequest request, HttpServletResponse response) throws IOException {
        String path=request.getRequestURI();
        if (!path.startsWith("/api/dp/v1/features/")) {
            response.sendError(404);
            return;
        }
        String query=request.getQueryString();
        var target=URI.create(origin+path+(query==null?"":"?"+query));
        var builder=HttpRequest.newBuilder(target).timeout(Duration.ofSeconds(90));
        for(String header:REQUEST_HEADERS) {
            String value=request.getHeader(header);
            if(value!=null) builder.header(header,value);
        }
        var stream=request.getInputStream();
        var content=request.getContentLengthLong()>0 || request.getHeader("Transfer-Encoding")!=null
            ? HttpRequest.BodyPublishers.ofInputStream(()->stream) : HttpRequest.BodyPublishers.noBody();
        try {
            var reply=client.send(builder.method(request.getMethod(),content).build(),
                    HttpResponse.BodyHandlers.ofInputStream());
            try(var body=reply.body()) {
                response.setStatus(reply.statusCode());
                for(String name:RESPONSE_HEADERS)
                    reply.headers().firstValue(name).ifPresent(value->response.setHeader(name,value));
                body.transferTo(response.getOutputStream());
            }
        } catch(InterruptedException e) {
            Thread.currentThread().interrupt();
            if (!response.isCommitted()) response.sendError(503);
        } catch(IOException e) {
            if (response.isCommitted()) throw e;
            response.sendError(503);
        }
    }
}

package com.iscp.dp;

import java.util.Map;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.web.bind.annotation.*;

@SpringBootApplication
@RestController
public class DemandPlanningApplication {
    public static void main(String[] args) {
        SpringApplication.run(DemandPlanningApplication.class, args);
    }

    @GetMapping("/api/dp/v1/health")
    Map<String,String> health() {
        return Map.of("service","iscp-dp","status","ok","environment","demo");
    }
}

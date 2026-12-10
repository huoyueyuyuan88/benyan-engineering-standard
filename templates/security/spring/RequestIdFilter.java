package com.benyan.security;

import java.io.IOException;
import java.util.regex.Pattern;

import org.slf4j.MDC;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

/**
 * Request ID 传递。
 *
 * 落实 standards/06-logging-observability.md：合法 X-Request-ID 优先继承，
 * 否则生成；响应头回传；MDC 中全程可用，供结构化日志与错误体引用。
 *
 * java-track 明确要求用 OncePerRequestFilter + MDC 实现，不要换成拦截器。
 */
@Component
@Order(Ordered.HIGHEST_PRECEDENCE)
public class RequestIdFilter extends OncePerRequestFilter {

    public static final String HEADER = "X-Request-ID";
    public static final String MDC_KEY = "request_id";

    /** 只继承形状受限的 id，避免日志注入与超长头。 */
    private static final Pattern SAFE = Pattern.compile("[A-Za-z0-9_-]{8,128}");

    @Override
    protected void doFilterInternal(
            HttpServletRequest request, HttpServletResponse response, FilterChain chain)
            throws ServletException, IOException {

        String incoming = request.getHeader(HEADER);
        String requestId = (incoming != null && SAFE.matcher(incoming).matches())
                ? incoming
                : "req_" + java.util.UUID.randomUUID().toString().replace("-", "").substring(0, 16);

        MDC.put(MDC_KEY, requestId);
        response.setHeader(HEADER, requestId);
        try {
            chain.doFilter(request, response);
        } finally {
            // 线程复用场景下不清理会串号，必须 remove 而不是覆盖为空串
            MDC.remove(MDC_KEY);
        }
    }

    /** 健康探针高频调用，不需要请求上下文，避免产生噪声日志。 */
    @Override
    protected boolean shouldNotFilter(HttpServletRequest request) {
        String path = request.getRequestURI();
        return "/health".equals(path) || "/ready".equals(path);
    }

    public static String currentRequestId() {
        String value = MDC.get(MDC_KEY);
        return value == null ? "" : value;
    }
}

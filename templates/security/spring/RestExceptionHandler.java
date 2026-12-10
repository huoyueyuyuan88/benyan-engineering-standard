package com.benyan.security;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.AuthenticationException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

/**
 * 统一错误契约。
 *
 * 落实 standards/05-errors.md：{"error":{"code","message","request_id","details"?}}。
 * 状态码表类别、code 供程序判断、message 供人理解、request_id 供排查。
 *
 * 客户端不得收到堆栈、SQL、文件路径、Secret、Token、内部服务地址——
 * 未预期异常一律收敛为 INTERNAL_ERROR，细节只进日志。
 */
@RestControllerAdvice
public class RestExceptionHandler {

    private static final Logger log = LoggerFactory.getLogger(RestExceptionHandler.class);

    /** 业务异常：由领域层抛出，携带对外可见的 code 与状态码。 */
    public static class ApiException extends RuntimeException {
        private final String code;
        private final HttpStatus status;

        public ApiException(String code, String message, HttpStatus status) {
            super(message);
            this.code = code;
            this.status = status;
        }

        public String code() {
            return code;
        }

        public HttpStatus status() {
            return status;
        }
    }

    @ExceptionHandler(ApiException.class)
    public ResponseEntity<Map<String, Object>> handleApi(ApiException ex) {
        return body(ex.status(), ex.code(), ex.getMessage(), null);
    }

    @ExceptionHandler(AuthenticationException.class)
    public ResponseEntity<Map<String, Object>> handleAuth(AuthenticationException ex) {
        // 不回传具体原因，避免协助探测密钥与算法
        return body(HttpStatus.UNAUTHORIZED, "UNAUTHENTICATED", "Authentication required", null);
    }

    @ExceptionHandler(AccessDeniedException.class)
    public ResponseEntity<Map<String, Object>> handleDenied(AccessDeniedException ex) {
        return body(HttpStatus.FORBIDDEN, "FORBIDDEN", "Access denied", null);
    }

    /** 422：details 固定为 [{field, reason}]，field 用点号表示嵌套。 */
    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<Map<String, Object>> handleValidation(MethodArgumentNotValidException ex) {
        List<Map<String, String>> details = ex.getBindingResult().getFieldErrors().stream()
                .map(error -> Map.of(
                        "field", error.getField(),
                        "reason", error.getCode() == null ? "invalid" : error.getCode()))
                .toList();
        return body(HttpStatus.UNPROCESSABLE_ENTITY, "VALIDATION_FAILED", "Validation failed", details);
    }

    @ExceptionHandler(Exception.class)
    public ResponseEntity<Map<String, Object>> handleUnexpected(Exception ex) {
        // 完整堆栈只进日志，并带上 request_id 以便关联链路
        log.error("unhandled_exception request_id={}", RequestIdFilter.currentRequestId(), ex);
        return body(HttpStatus.INTERNAL_SERVER_ERROR, "INTERNAL_ERROR", "Internal server error", null);
    }

    private ResponseEntity<Map<String, Object>> body(
            HttpStatus status, String code, String message, Object details) {

        Map<String, Object> error = new LinkedHashMap<>();
        error.put("code", code);
        error.put("message", message);
        error.put("request_id", RequestIdFilter.currentRequestId());
        if (details != null) {
            error.put("details", details);
        }

        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("error", error);
        return ResponseEntity.status(status).body(payload);
    }
}

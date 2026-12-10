package com.benyan.security;

import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.stereotype.Component;

/**
 * 对象级权限判定。
 *
 * 落实 standards/16-security.md「对象级权限必须逐次校验」：
 * 已登录不等于有权限，必须判断"该用户对这个资源有权限"。
 *
 * 用法（在 service 或 controller 上）：
 *   {@code @PreAuthorize("@access.canReadTask(#taskId)")}
 * 注意：表达式里的 id 必须来自方法参数或服务端查询结果，
 * 绝不能来自客户端传入的 userId / tenantId。
 *
 * 资源存在性本身敏感时（可借 id 探测他人数据），跨主体访问返回 404 而不是 403；
 * 同一资源必须始终采用同一种策略。
 */
@Component("access")
public class ObjectAccessGuard {

    /** 当前主体的 subject；未认证返回 null。 */
    public String subject() {
        Authentication authentication = SecurityContextHolder.getContext().getAuthentication();
        if (authentication == null || !authentication.isAuthenticated()) {
            return null;
        }
        Object principal = authentication.getPrincipal();
        if (principal instanceof Jwt jwt) {
            return jwt.getSubject();
        }
        return authentication.getName();
    }

    /** 当前主体所属租户，只能取自令牌声明。 */
    public String tenantId() {
        Authentication authentication = SecurityContextHolder.getContext().getAuthentication();
        if (authentication != null && authentication.getPrincipal() instanceof Jwt jwt) {
            return jwt.getClaimAsString("tenant_id");
        }
        return null;
    }

    public boolean hasScope(String scope) {
        Authentication authentication = SecurityContextHolder.getContext().getAuthentication();
        if (authentication == null) {
            return false;
        }
        for (GrantedAuthority authority : authentication.getAuthorities()) {
            if (scope.equals(authority.getAuthority())) {
                return true;
            }
        }
        return false;
    }

    /**
     * 判定当前主体能否读取该资源。
     *
     * @param ownerId  资源所有者，来自服务端查询结果
     * @param tenant   资源所属租户，来自服务端查询结果
     */
    public boolean canRead(String ownerId, String tenant) {
        String subject = subject();
        if (subject == null) {
            return false;
        }
        if (hasScope("task:read:any")) {
            return true;
        }
        String tokenTenant = tenantId();
        if (tokenTenant == null || !tokenTenant.equals(tenant)) {
            return false;
        }
        return subject.equals(ownerId);
    }

    /** 拒绝时抛 404，掩盖资源是否存在。 */
    public void requireRead(String ownerId, String tenant) {
        if (!canRead(ownerId, tenant)) {
            throw new RestExceptionHandler.ApiException(
                    "NOT_FOUND", "Resource not found", HttpStatus.NOT_FOUND);
        }
    }
}

import request from "../utils/request";

export function getPermissionList(resourceType, resourceId) {
    return request({
        url: `/permissions/${resourceType}/${resourceId}`,
        method: "get",
    });
}

export function grantPermission(resourceType, resourceId, data) {
    return request({
        url: `/permissions/${resourceType}/${resourceId}`,
        method: "post",
        params: data,
    });
}

export function revokePermission(permissionId) {
    return request({
        url: `/permissions/${permissionId}`,
        method: "delete",
    });
}

export function getMyMenuPermissions() {
    return request({
        url: "/permissions/me/menus",
        method: "get",
    });
}

export function getMenuDefinitions() {
    return request({
        url: "/permissions/admin/menu-definitions",
        method: "get",
    });
}

export function getUserMenuPermissions(userId) {
    return request({
        url: `/permissions/admin/users/${userId}/menus`,
        method: "get",
    });
}

export function updateUserMenuPermissions(userId, permissionKeys) {
    return request({
        url: `/permissions/admin/users/${userId}/menus`,
        method: "put",
        data: { permission_keys: permissionKeys },
    });
}

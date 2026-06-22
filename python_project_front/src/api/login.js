import request from "../utils/request";

// 登录接口
export function loginApi(data) {
    return request({
        url: "/login",
        method: "post",
        data,
    });
}


// 注册
export function registerApi(data) {
    return request({
        url: "/register",
        method: "post",
        data,
    });
}

// 获取用户信息
export function getUserInfo() {
    return request({
        url: "/user/info",
        method: "get",
    });
}

// 获取用户列表（用于资源授权）
export function getUserList() {
    return request({
        url: "/user/list",
        method: "get",
    });
}

// 修改密码
export function changePassword(data) {
    return request({
        url: "/user/change-password",
        method: "post",
        data,
    });
}

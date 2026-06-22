import request from "../utils/request";

// 首页统计数据
export function getDashboardStats() {
    return request({
        url: "/dashboard/stats",
        method: "get",
    });
}

// 最近动态
export function getRecentActivities() {
    return request({
        url: "/dashboard/activities",
        method: "get",
    });
}

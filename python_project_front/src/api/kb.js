import request from "../utils/request";

// 知识库列表
export function getKbList() {
    return request({
        url: "/kb",
        method: "get",
    });
}

// 创建知识库
export function createKb(data) {
    return request({
        url: "/kb",
        method: "post",
        data,
    });
}

// 删除知识库
export function deleteKb(kbId) {
    return request({
        url: `/kb/${kbId}`,
        method: "delete",
    });
}

// 兼容配置页命名
export const getKnowledgeBaseList = getKbList;

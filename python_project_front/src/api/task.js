import request from "../utils/request";

export function getTaskList(params = {}) {
    return request({
        url: "/tasks",
        method: "get",
        params,
    });
}

export function getTaskDetail(taskId) {
    return request({
        url: `/tasks/${taskId}`,
        method: "get",
    });
}

export function retryTask(taskId) {
    return request({
        url: `/tasks/${taskId}/retry`,
        method: "post",
    });
}

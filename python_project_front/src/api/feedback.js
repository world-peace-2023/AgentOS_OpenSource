import request from "../utils/request";

export function createFeedback(data) {
    return request({
        url: "/feedback",
        method: "post",
        data,
    });
}

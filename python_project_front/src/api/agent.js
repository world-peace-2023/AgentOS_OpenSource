import request from "../utils/request";

export function getAgentConversations(params = {}) {
    return request({
        url: "/agent/conversations",
        method: "get",
        params,
    });
}

export function createAgentConversation(data = {}) {
    return request({
        url: "/agent/conversations",
        method: "post",
        params: data,
    });
}

export function getAgentMessages(convId) {
    return request({
        url: `/agent/conversations/${convId}/messages`,
        method: "get",
    });
}

export function deleteAgentConversation(convId) {
    return request({
        url: `/agent/conversations/${convId}`,
        method: "delete",
    });
}

export function sendAgentMessage(data) {
    return request({
        url: "/agent/chat",
        method: "post",
        data,
        timeout: 180000,
    });
}

export function getAgentStreamChatUrl() {
    return "/api/agent/chat/stream";
}

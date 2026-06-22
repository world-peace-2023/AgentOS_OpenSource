import request from "../utils/request";

// 获取会话列表
export function getConversations() {
    return request({
        url: "/rag/conversations",
        method: "get",
    });
}

// 获取会话消息
export function getMessages(convId) {
    return request({
        url: `/rag/conversations/${convId}/messages`,
        method: "get",
    });
}

// 删除会话
export function deleteConversation(convId) {
    return request({
        url: `/rag/conversations/${convId}`,
        method: "delete",
    });
}

// 发送消息（非流式）
export function sendMessage(data) {
    return request({
        url: "/rag/chat",
        method: "post",
        data,
    });
}

// 创建新会话
export function createConversation(kbId) {
    return request({
        url: "/rag/conversations",
        method: "post",
        params: { kb_id: kbId },
    });
}

// 流式聊天 URL（供 EventSource 使用）
export function getStreamChatUrl() {
    return "/api/rag/chat/stream";
}

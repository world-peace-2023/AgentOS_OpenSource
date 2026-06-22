import request from "../utils/request";

export function getConfigList(configType) {
    return request({
        url: "/config/llm/list",
        method: "get",
        params: { config_type: configType },
    });
}

export function createConfig(configType, data) {
    return request({
        url: "/config/llm",
        method: "post",
        params: {
            config_type: configType,
            ...data,
        },
    });
}

export function deleteConfig(configId) {
    return request({
        url: `/config/llm/${configId}`,
        method: "delete",
    });
}

export function toggleConfigActive(configId, isActive) {
    return request({
        url: `/config/llm/${configId}/active`,
        method: "patch",
        params: { is_active: isActive },
    });
}

export function setConfigDefault(configId) {
    return request({
        url: `/config/llm/${configId}/default`,
        method: "patch",
    });
}

export function checkConfigStatus() {
    return request({
        url: "/config/check",
        method: "get",
    });
}

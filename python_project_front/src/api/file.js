import request from "../utils/request";

// 上传文件
export function uploadFiles(files, kbId, autoParse = false) {
    const formData = new FormData();
    files.forEach(file => formData.append("files", file));
    if (kbId) formData.append("kb_id", kbId);
    formData.append("auto_parse", String(autoParse));
    return request({
        url: "/file/upload",
        method: "post",
        data: formData,
        headers: { "Content-Type": "multipart/form-data" },
    });
}

// 文件列表
export function getFileList(params) {
    return request({
        url: "/file/list",
        method: "get",
        params,
    });
}

// 删除文件
export function deleteFile(fileId) {
    return request({
        url: `/file/${fileId}`,
        method: "delete",
    });
}

// 触发文件解析
export function parseFile(fileId, config = {}) {
    return request({
        url: `/file/${fileId}/parse`,
        method: "post",
        ...config,
    });
}

// 获取下载链接
export function getDownloadUrl(fileId) {
    return request({
        url: `/file/${fileId}/download`,
        method: "get",
    });
}

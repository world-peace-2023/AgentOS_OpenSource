import request from "../utils/request";

// 创建数据源
export function createDataSource(data) {
    return request({
        url: "/text2sql/data-source",
        method: "post",
        params: data,
    });
}

// 数据源列表
export function getDataSourceList() {
    return request({
        url: "/text2sql/data-source",
        method: "get",
    });
}

// 测试数据源连接（根据已保存的ID）
export function testDataSource(id) {
    return request({
        url: `/text2sql/data-source/${id}/test`,
        method: "post",
    });
}

// 测试数据源连接（无需保存，直接传连接参数）
export function testDataSourceRaw(data) {
    return request({
        url: "/text2sql/data-source/test",
        method: "post",
        params: data,
    });
}

// 更新数据源
export function updateDataSource(id, data) {
    return request({
        url: `/text2sql/data-source/${id}`,
        method: "put",
        params: data,
    });
}

// 删除数据源
export function deleteDataSource(id) {
    return request({
        url: `/text2sql/data-source/${id}`,
        method: "delete",
    });
}

// 获取数据源 Schema
export function getDataSourceSchema(id) {
    return request({
        url: `/text2sql/data-source/${id}/schema`,
        method: "get",
    });
}

// 获取数据源下的所有表
export function getDataSourceTables(id) {
    return request({
        url: `/text2sql/data-source/${id}/tables`,
        method: "get",
    });
}

// 获取表字段信息
export function getTableColumns(dataSourceId, tableName) {
    return request({
        url: `/text2sql/data-source/${dataSourceId}/tables/${encodeURIComponent(tableName)}/columns`,
        method: "get",
    });
}

// 分页查询表数据
export function getTableData(dataSourceId, tableName, page = 1, pageSize = 20) {
    return request({
        url: `/text2sql/data-source/${dataSourceId}/tables/${encodeURIComponent(tableName)}/data`,
        method: "get",
        params: { page, page_size: pageSize },
    });
}

// 更新表/字段注释
export function getTableMetadata(dataSourceId, tableName) {
    return request({
        url: "/text2sql/table-metadata",
        method: "get",
        params: { data_source_id: dataSourceId, table_name: tableName },
    });
}

export function updateTableComment(data) {
    return request({
        url: "/text2sql/table-metadata",
        method: "put",
        params: data,
    });
}

// text2sql 自然语言查询
export function text2sqlQuery(dataSourceId, question) {
    return request({
        url: "/text2sql/query",
        method: "post",
        params: { data_source_id: dataSourceId, question },
        timeout: 300000,
    });
}

// 按需生成查询结果分析
export function analyzeQuery(historyId) {
    return request({
        url: `/text2sql/history/${historyId}/analyze`,
        method: "post",
        timeout: 300000,
    });
}

// 查询历史
export function getQueryHistory(params = {}) {
    return request({
        url: "/text2sql/history",
        method: "get",
        params,
    });
}

// 删除查询历史
export function deleteQueryHistory(id) {
    return request({
        url: `/text2sql/history/${id}`,
        method: "delete",
    });
}

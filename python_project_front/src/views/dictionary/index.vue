<template>
  <div class="dictionary-page">
    <div class="dictionary-body">
      <!-- 左侧表列表 -->
      <div class="table-sidebar">
        <div class="source-switcher">
          <div class="source-label">当前数据源</div>
          <div class="source-control">
            <el-select
              v-model="selectedDataSourceId"
              placeholder="暂无数据源"
              size="small"
              class="source-select"
              @change="handleDataSourceChange"
            >
              <el-option
                v-for="ds in dataSourceList"
                :key="ds.id"
                :label="ds.name"
                :value="ds.id"
              />
            </el-select>
            <el-button :icon="Refresh" size="small" circle @click="loadDataSources" />
          </div>
          <p>{{ currentDataSourceDescription }}</p>
        </div>
        <div class="sidebar-title">
          <span>数据表</span>
          <span class="table-count">({{ tableList.length }})</span>
        </div>
        <el-input
          v-model="tableSearch"
          placeholder="搜索表名..."
          size="small"
          :prefix-icon="Search"
          clearable
          class="table-search"
        />
        <div class="table-list">
          <div
            v-for="table in filteredTables"
            :key="table"
            :class="['table-item', { active: currentTable === table }]"
            @click="selectTable(table)"
          >
            <el-icon class="table-icon"><Grid /></el-icon>
            <span class="table-name">{{ table }}</span>
          </div>
          <el-empty v-if="!selectedDataSourceId" description="暂无可用数据源" :image-size="48" />
          <el-empty v-if="filteredTables.length === 0" description="无匹配表" :image-size="40" />
        </div>
      </div>

      <!-- 右侧详情 -->
      <div class="table-detail">
        <div v-if="!selectedDataSourceId" class="detail-empty">
          <div class="detail-empty-card">
            <div class="detail-empty-icon">DB</div>
            <h3>还没有可用数据源</h3>
            <p>请先在智能问数或数据源管理里添加数据库连接，添加后这里会自动展示表结构。</p>
          </div>
        </div>

        <div v-else-if="!currentTable" class="detail-empty">
          <div class="detail-empty-card">
            <div class="detail-empty-icon">表</div>
            <h3>从左侧挑一张表开始</h3>
            <p>选中表后，这里会显示字段、类型、主键、原生注释和你补充的业务注释。</p>
          </div>
        </div>

        <template v-else>
          <div class="detail-header">
            <div class="detail-title">
              <el-icon :size="20"><Grid /></el-icon>
              <div>
                <span>{{ currentTable }}</span>
                <p>{{ tableComment || "还没有表说明，建议补充这张表的业务用途，智能问数会更容易选对表。" }}</p>
              </div>
            </div>
            <div class="detail-source">
              <span class="detail-source-label">当前数据源</span>
              <strong class="detail-source-name">{{ currentDataSourceName }}</strong>
              <span class="detail-source-meta">{{ currentDataSourceDatabase }}</span>
            </div>
            <div class="detail-actions">
              <el-button :icon="Edit" size="small" @click="openTableCommentEdit">
                {{ tableComment ? "编辑表说明" : "添加表说明" }}
              </el-button>
              <el-button type="primary" :icon="View" size="small" @click="openDataPreview">
                查看数据
              </el-button>
            </div>
          </div>

          <el-table
            :data="columnList"
            style="width: 100%"
            empty-text="暂无字段信息"
            size="small"
            border
          >
            <el-table-column prop="name" label="字段名" min-width="140" show-overflow-tooltip />
            <el-table-column prop="type" label="类型" width="120" show-overflow-tooltip />
            <el-table-column label="主键" width="70" align="center">
              <template #default="{ row }">
                <el-tag v-if="row.is_primary_key" type="danger" size="small">PK</el-tag>
                <span v-else style="color: rgba(255,255,255,0.2)">-</span>
              </template>
            </el-table-column>
            <el-table-column label="允许空" width="80" align="center">
              <template #default="{ row }">
                <el-tag v-if="row.nullable" type="info" size="small">是</el-tag>
                <el-tag v-else type="warning" size="small">否</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="native_comment" label="原生注释" min-width="160" show-overflow-tooltip>
              <template #default="{ row }">
                <span v-if="row.native_comment">{{ row.native_comment }}</span>
                <span v-else style="color: rgba(255,255,255,0.25)">-</span>
              </template>
            </el-table-column>
            <el-table-column prop="user_comment" label="自定义注释" min-width="180">
              <template #default="{ row }">
                <div v-if="row.user_comment" class="comment-cell">
                  <span>{{ row.user_comment }}</span>
                  <el-button type="primary" link size="small" :icon="Edit" @click="openCommentEdit(row)">
                    编辑
                  </el-button>
                </div>
                <div v-else class="comment-cell empty">
                  <span style="color: rgba(255,255,255,0.25)">未设置</span>
                  <el-button type="primary" link size="small" :icon="Edit" @click="openCommentEdit(row)">
                    添加
                  </el-button>
                </div>
              </template>
            </el-table-column>
          </el-table>
        </template>
      </div>
    </div>

    <!-- 数据预览弹窗 -->
    <el-dialog
      v-model="previewVisible"
      :title="`数据预览 - ${currentTable}`"
      width="860px"
      :close-on-click-modal="false"
      destroy-on-close
    >
      <el-table
        v-loading="previewLoading"
        :data="previewRows"
        style="width: 100%"
        size="small"
        max-height="480"
        border
      >
        <el-table-column
          v-for="col in previewColumns"
          :key="col"
          :prop="col"
          :label="col"
          min-width="120"
          show-overflow-tooltip
        />
      </el-table>

      <el-pagination
        v-model:current-page="previewPage"
        v-model:page-size="previewPageSize"
        :page-sizes="[10, 20, 50, 100]"
        :total="previewTotal"
        layout="total, sizes, prev, pager, next"
        class="preview-pagination"
        @size-change="loadPreview"
        @current-change="loadPreview"
      />
    </el-dialog>

    <!-- 注释编辑弹窗 -->
    <el-dialog
      v-model="commentVisible"
      title="编辑注释"
      width="480px"
      :close-on-click-modal="false"
      destroy-on-close
    >
      <div class="comment-target">
        <el-tag size="small" effect="dark">{{ currentTable }}</el-tag>
        <el-icon v-if="editingColumn"><ArrowRight /></el-icon>
        <el-tag v-if="editingColumn" type="success" size="small" effect="dark">{{ editingColumn.name }}</el-tag>
        <el-tag v-else type="success" size="small" effect="dark">表说明</el-tag>
      </div>
      <el-input
        v-model="editingComment"
        type="textarea"
        :rows="4"
        :placeholder="editingColumn ? '请输入该字段的业务含义、枚举值说明等，用于提升智能问数准确性...' : '请输入这张表的业务用途、核心数据范围、常见查询场景，例如：订单商品明细表，记录每个订单下的商品、数量和金额。'"
        maxlength="500"
        show-word-limit
      />
      <template #footer>
        <el-button @click="commentVisible = false">取消</el-button>
        <el-button type="primary" :loading="commentSubmitting" @click="saveComment">
          保存
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from "vue";
import { ElMessage } from "element-plus";
import {
  Refresh,
  Search,
  Grid,
  View,
  Edit,
  ArrowRight,
} from "@element-plus/icons-vue";
import {
  getDataSourceList as getText2sqlDataSourceList,
  getDataSourceTables,
  getTableMetadata,
  getTableColumns,
  getTableData,
  updateTableComment,
} from "../../api/text2sql";

const dataSourceList = ref([]);
const selectedDataSourceId = ref(null);
const tableList = ref([]);
const tableSearch = ref("");
const currentTable = ref("");
const tableComment = ref("");
const columnList = ref([]);
const loading = ref(false);

// 数据预览
const previewVisible = ref(false);
const previewLoading = ref(false);
const previewColumns = ref([]);
const previewRows = ref([]);
const previewTotal = ref(0);
const previewPage = ref(1);
const previewPageSize = ref(20);

// 注释编辑
const commentVisible = ref(false);
const commentSubmitting = ref(false);
const editingColumn = ref(null);
const editingComment = ref("");

const filteredTables = computed(() => {
  if (!tableSearch.value) return tableList.value;
  const kw = tableSearch.value.toLowerCase();
  return tableList.value.filter((t) => t.toLowerCase().includes(kw));
});

const currentDataSourceDescription = computed(() => {
  const item = dataSourceList.value.find((ds) => ds.id === selectedDataSourceId.value);
  if (!item) return "系统会自动展示第一个可用数据源。";
  return item.description || item.database || "当前数据源暂未填写描述。";
});

const currentDataSource = computed(() => {
  return dataSourceList.value.find((ds) => ds.id === selectedDataSourceId.value) || null;
});

const currentDataSourceName = computed(() => {
  return currentDataSource.value?.name || "未选择";
});

const currentDataSourceDatabase = computed(() => {
  const item = currentDataSource.value;
  if (!item) return "暂无连接";
  const type = item.db_type || "database";
  return `${type} · ${item.database || "未命名数据库"}`;
});

async function loadDataSources() {
  try {
    const res = await getText2sqlDataSourceList();
    dataSourceList.value = res.data?.data || [];
    if (!selectedDataSourceId.value && dataSourceList.value.length > 0) {
      selectedDataSourceId.value = dataSourceList.value[0].id;
      await handleDataSourceChange();
    }
  } catch (err) {
    console.error("加载数据源失败", err);
  }
}

async function handleDataSourceChange() {
  currentTable.value = "";
  tableComment.value = "";
  columnList.value = [];
  tableList.value = [];
  if (!selectedDataSourceId.value) return;

  loading.value = true;
  try {
    const res = await getDataSourceTables(selectedDataSourceId.value);
    tableList.value = res.data?.data || [];
    if (tableList.value.length > 0) {
      await selectTable(tableList.value[0]);
    }
  } catch (err) {
    console.error("加载表列表失败", err);
    ElMessage.error("加载表列表失败");
  } finally {
    loading.value = false;
  }
}

async function selectTable(tableName) {
  currentTable.value = tableName;
  tableComment.value = "";
  try {
    const [columnsRes, metadataRes] = await Promise.all([
      getTableColumns(selectedDataSourceId.value, tableName),
      getTableMetadata(selectedDataSourceId.value, tableName),
    ]);
    columnList.value = columnsRes.data?.data || [];
    tableComment.value = metadataRes.data?.data?.table_comment || "";
  } catch (err) {
    console.error("加载字段信息失败", err);
    ElMessage.error("加载字段信息失败");
  }
}

async function openDataPreview() {
  if (!currentTable.value) return;
  previewVisible.value = true;
  previewPage.value = 1;
  await loadPreview();
}

async function loadPreview() {
  previewLoading.value = true;
  try {
    const res = await getTableData(
      selectedDataSourceId.value,
      currentTable.value,
      previewPage.value,
      previewPageSize.value
    );
    const data = res.data?.data || {};
    previewColumns.value = data.columns || [];
    previewRows.value = (data.rows || []).map((row) => {
      const obj = {};
      data.columns.forEach((col, idx) => {
        obj[col] = row[idx];
      });
      return obj;
    });
    previewTotal.value = data.total || 0;
  } catch (err) {
    console.error("加载数据预览失败", err);
    ElMessage.error("加载数据预览失败");
  } finally {
    previewLoading.value = false;
  }
}

function openCommentEdit(row) {
  editingColumn.value = row;
  editingComment.value = row.user_comment || "";
  commentVisible.value = true;
}

function openTableCommentEdit() {
  editingColumn.value = null;
  editingComment.value = tableComment.value || "";
  commentVisible.value = true;
}

async function saveComment() {
  if (!currentTable.value) return;
  commentSubmitting.value = true;
  try {
    const payload = {
      data_source_id: selectedDataSourceId.value,
      table_name: currentTable.value,
      comment: editingComment.value.trim() || null,
    };
    if (editingColumn.value?.name) {
      payload.column_name = editingColumn.value.name;
    }
    await updateTableComment(payload);
    ElMessage.success("注释保存成功");
    commentVisible.value = false;
    if (!editingColumn.value) {
      tableComment.value = editingComment.value.trim();
    }
    // 刷新字段列表
    await selectTable(currentTable.value);
  } catch (err) {
    console.error("保存注释失败", err);
    ElMessage.error("保存注释失败");
  } finally {
    commentSubmitting.value = false;
  }
}

onMounted(() => {
  loadDataSources();
});
</script>

<style scoped>
.dictionary-page {
  display: flex;
  flex-direction: column;
  height: calc(100vh - 112px);
  gap: 16px;
}

.toolbar {
  display: flex;
  align-items: center;
  gap: 12px;
}

.dictionary-body {
  flex: 1;
  display: flex;
  gap: 16px;
  overflow: hidden;
}

/* 左侧表列表 */
.table-sidebar {
  width: 240px;
  flex-shrink: 0;
  background: rgba(255, 255, 255, 0.02);
  border: 1px solid rgba(255, 255, 255, 0.06);
  border-radius: 12px;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.sidebar-title {
  padding: 14px 16px;
  font-size: 14px;
  font-weight: 600;
  color: #fff;
  border-bottom: 1px solid rgba(255, 255, 255, 0.06);
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.table-count {
  font-size: 12px;
  font-weight: 400;
  color: rgba(255, 255, 255, 0.4);
}

.source-switcher {
  padding: 14px 14px 10px;
  border-bottom: 1px solid var(--app-border);
  background: #ffffff;
}

.source-label {
  margin-bottom: 8px;
  color: var(--app-text-soft);
  font-size: 12px;
}

.source-control {
  display: flex;
  align-items: center;
  gap: 8px;
}

.source-select {
  flex: 1;
}

.source-switcher p {
  margin: 8px 0 0;
  color: var(--app-text-soft);
  font-size: 12px;
  line-height: 1.5;
}

.source-switcher :deep(.el-input__wrapper) {
  background: #ffffff !important;
  border: 1px solid var(--app-border) !important;
  box-shadow: none !important;
}
.table-search {
  padding: 10px 12px;
}
.table-search :deep(.el-input__wrapper) {
  background: rgba(255, 255, 255, 0.04);
  box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.08) inset;
}
.table-search :deep(.el-input__inner) {
  color: #e5e7eb;
}
.table-list {
  flex: 1;
  overflow-y: auto;
  padding: 0 8px 8px;
}
.table-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 10px;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.2s ease;
  margin-bottom: 2px;
}
.table-item:hover {
  background: rgba(255, 255, 255, 0.04);
}
.table-item.active {
  background: rgba(64, 158, 255, 0.1);
}
.table-item.active .table-name {
  color: #409eff;
}
.table-icon {
  color: rgba(255, 255, 255, 0.3);
  font-size: 14px;
}
.table-name {
  font-size: 13px;
  color: rgba(255, 255, 255, 0.7);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* 右侧详情 */
.table-detail {
  flex: 1;
  background: rgba(255, 255, 255, 0.02);
  border: 1px solid rgba(255, 255, 255, 0.06);
  border-radius: 12px;
  padding: 20px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
}
.detail-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  margin-bottom: 16px;
  gap: 16px;
}
.detail-title {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  font-size: 16px;
  font-weight: 600;
  color: #fff;
  min-width: 0;
}
.detail-title .el-icon {
  color: #409eff;
  margin-top: 2px;
  flex-shrink: 0;
}
.detail-title span {
  display: block;
  overflow-wrap: anywhere;
}
.detail-title p {
  max-width: 760px;
  margin: 6px 0 0;
  font-size: 13px;
  line-height: 1.7;
  font-weight: 400;
  color: rgba(255, 255, 255, 0.5);
}
.detail-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
}

.detail-source {
  min-width: 240px;
  max-width: 420px;
  padding: 8px 14px;
  border-radius: 999px;
  background: #fbfaf6;
  border: 1px solid var(--app-border);
  display: flex;
  align-items: center;
  gap: 10px;
  color: var(--app-text-soft);
  flex-shrink: 1;
}

.detail-source-label {
  font-size: 12px;
  color: var(--app-text-soft);
}

.detail-source-name {
  color: var(--app-text);
  font-size: 14px;
  font-weight: 700;
}

.detail-source-meta {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--app-text-soft);
  font-size: 12px;
}

.comment-cell {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.comment-cell span {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.comment-target {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 16px;
  padding: 10px 12px;
  background: rgba(255, 255, 255, 0.03);
  border-radius: 8px;
  border: 1px solid rgba(255, 255, 255, 0.06);
}

.preview-pagination {
  margin-top: 16px;
  justify-content: flex-end;
}

.detail-empty {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px 0;
}

.detail-empty-card {
  max-width: 520px;
  padding: 28px 30px;
  border-radius: 20px;
  text-align: center;
  background: #faf8f2;
  border: 1px solid var(--app-border);
}

.detail-empty-icon {
  width: 54px;
  height: 54px;
  margin: 0 auto 16px;
  border-radius: 18px;
  display: grid;
  place-items: center;
  background: var(--app-brand-soft);
  color: var(--app-brand-deep);
  font-size: 22px;
  font-weight: 700;
}

.detail-empty-card h3 {
  margin: 0 0 10px;
  color: var(--app-text);
  font-size: 20px;
}

.detail-empty-card p {
  margin: 0;
  color: var(--app-text-soft);
  line-height: 1.8;
}

/* 深色表格覆盖 */
:deep(.el-table) {
  background: transparent !important;
  --el-table-bg-color: transparent;
  --el-table-tr-bg-color: transparent;
  --el-table-header-bg-color: rgba(255, 255, 255, 0.03);
  --el-table-row-hover-bg-color: rgba(255, 255, 255, 0.04);
  --el-table-border-color: rgba(255, 255, 255, 0.06);
  --el-table-text-color: rgba(255, 255, 255, 0.85);
  --el-table-header-text-color: rgba(255, 255, 255, 0.6);
}
:deep(.el-table th.el-table__cell) {
  background: rgba(255, 255, 255, 0.03) !important;
  color: rgba(255, 255, 255, 0.6) !important;
  border-bottom: 1px solid rgba(255, 255, 255, 0.06) !important;
}
:deep(.el-table td.el-table__cell) {
  border-bottom: 1px solid rgba(255, 255, 255, 0.06) !important;
  color: rgba(255, 255, 255, 0.85) !important;
}
:deep(.el-table__body tr:hover > td) {
  background: rgba(255, 255, 255, 0.04) !important;
}
:deep(.el-table__empty-text) {
  color: rgba(255, 255, 255, 0.4) !important;
}

/* GPT-like light overrides */
.dictionary-page {
  color: var(--app-text);
}

.table-sidebar,
.table-detail {
  background: rgba(255, 255, 255, 0.86) !important;
  border: 1px solid var(--app-border) !important;
  border-radius: 20px;
  box-shadow: var(--app-shadow-soft);
}

.sidebar-title,
.detail-title {
  color: var(--app-text) !important;
  font-weight: 700;
}

.detail-title p {
  color: var(--app-text-soft) !important;
}

.sidebar-title {
  border-bottom-color: var(--app-border) !important;
  background: #ffffff;
}

.table-count,
.table-icon {
  color: var(--app-text-soft) !important;
}

.table-search :deep(.el-input__wrapper) {
  background: #ffffff !important;
  border: 1px solid var(--app-border) !important;
  box-shadow: none !important;
}

.table-search :deep(.el-input__inner) {
  color: var(--app-text) !important;
}

.table-item {
  color: var(--app-text);
  border: 1px solid transparent;
}

.table-item:hover {
  background: #f7f7f4 !important;
  border-color: var(--app-border);
}

.table-item.active {
  background: var(--app-brand-soft) !important;
  border-color: rgba(16, 163, 127, 0.25);
}

.table-item.active .table-name,
.detail-title .el-icon {
  color: var(--app-brand-deep) !important;
}

.table-name {
  color: var(--app-text) !important;
}

.comment-target {
  background: #f7f7f4 !important;
  border-color: var(--app-border) !important;
}

:deep(.el-table) {
  background: #ffffff !important;
  --el-table-bg-color: #ffffff;
  --el-table-tr-bg-color: #ffffff;
  --el-table-header-bg-color: #f5f4ef;
  --el-table-row-hover-bg-color: #f8f7f2;
  --el-table-border-color: #e9e6dd;
  --el-table-text-color: #33363b;
  --el-table-header-text-color: #6b6f76;
}

:deep(.el-table th.el-table__cell) {
  background: #f5f4ef !important;
  color: var(--app-text-muted) !important;
  border-bottom-color: var(--app-border) !important;
}

:deep(.el-table td.el-table__cell) {
  color: var(--app-text) !important;
  border-bottom-color: var(--app-border) !important;
}

:deep(.el-table__body tr:hover > td) {
  background: #f8f7f2 !important;
}

:deep(.el-table__empty-text) {
  color: var(--app-text-soft) !important;
}

@media (max-width: 900px) {
  .dictionary-page {
    height: auto;
  }

  .dictionary-body {
    flex-direction: column;
  }

  .table-sidebar {
    width: 100%;
    max-height: 280px;
  }

  .detail-header {
    flex-direction: column;
  }

  .detail-source {
    width: 100%;
    max-width: none;
    border-radius: 14px;
  }
}
</style>

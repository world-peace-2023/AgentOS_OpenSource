<template>
  <div class="page-container">
    <div class="page-header">
      <h3>文件管理</h3>
      <div class="header-actions">
        <div class="auto-parse-wrap">
          <el-switch
            v-model="autoParseEnabled"
            active-text="上传后自动解析"
            inline-prompt
            style="margin-right: 12px"
          />
          <span class="auto-parse-hint" v-if="autoParseEnabled">已开启：上传后将自动开始解析</span>
          <span class="auto-parse-hint muted" v-else>关闭：上传后需手动点击解析</span>
        </div>
        <el-button type="primary" :icon="Plus" @click="openUploadDialog">上传文件</el-button>
      </div>
    </div>

    <el-card shadow="never" class="file-card">
      <el-table
        v-loading="loading"
        :data="fileList"
        style="width: 100%"
        empty-text="暂无文件"
      >
        <el-table-column prop="filename" label="文件名" min-width="200" show-overflow-tooltip>
          <template #default="{ row }">
            <div class="file-name-cell">
              <el-icon class="file-icon" :size="18">
                <Document v-if="isTextFile(row.filename)" />
                <DocumentCopy v-else-if="isDocFile(row.filename)" />
                <Folder v-else />
              </el-icon>
              <span class="filename-text">{{ row.filename }}</span>
            </div>
          </template>
        </el-table-column>

        <el-table-column prop="size" label="大小" width="120">
          <template #default="{ row }">
            {{ formatSize(row.size) }}
          </template>
        </el-table-column>

        <el-table-column prop="status" label="状态" width="120">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)" size="small" effect="dark">
              {{ statusLabel(row.status) }}
            </el-tag>
          </template>
        </el-table-column>

        <el-table-column prop="chunk_count" label="切片" width="90">
          <template #default="{ row }">
            {{ row.chunk_count || 0 }}
          </template>
        </el-table-column>

        <el-table-column prop="kb_name" label="所属知识库" width="150" show-overflow-tooltip>
          <template #default="{ row }">
            <span>{{ row.kb_name || "—" }}</span>
            <el-tag v-if="row.kb_is_public" size="small" type="success" effect="plain" class="kb-public-tag">公共</el-tag>
          </template>
        </el-table-column>

        <el-table-column prop="created_at" label="上传时间" width="180">
          <template #default="{ row }">
            {{ formatDate(row.created_at) }}
          </template>
        </el-table-column>

        <el-table-column label="操作" width="220" fixed="right">
          <template #default="{ row }">
            <el-button
              v-if="['uploaded', 'failed'].includes(row.status)"
              type="primary"
              link
              size="small"
              :icon="Cpu"
              :loading="parsingIds.has(row.id)"
              @click="handleParse(row)"
            >
              {{ parsingIds.has(row.id) ? "提交中" : "解析" }}
            </el-button>
            <el-button
              type="primary"
              link
              size="small"
              :icon="Download"
              @click="handleDownload(row)"
            >
              下载
            </el-button>
            <el-button
              type="danger"
              link
              size="small"
              :icon="Delete"
              @click="handleDelete(row)"
            >
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination-wrapper">
        <el-pagination
          v-model:current-page="page"
          v-model:page-size="pageSize"
          :page-sizes="[10, 20, 50]"
          :total="total"
          layout="total, sizes, prev, pager, next"
          background
          @size-change="handleSizeChange"
          @current-change="handlePageChange"
        />
      </div>
    </el-card>

    <el-card shadow="never" class="task-card">
      <template #header>
        <div class="task-card-header">
          <span>任务中心</span>
          <el-button text type="primary" @click="loadTasks">刷新</el-button>
        </div>
      </template>
      <el-table
        v-loading="taskLoading"
        :data="taskList"
        style="width: 100%"
        empty-text="暂无处理任务"
      >
        <el-table-column prop="id" label="任务" width="90" />
        <el-table-column prop="file_id" label="文件ID" width="90" />
        <el-table-column prop="stage" label="阶段" width="120">
          <template #default="{ row }">
            {{ statusLabel(row.stage) }}
          </template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="120">
          <template #default="{ row }">
            <el-tag :type="taskStatusType(row.status)" size="small" effect="dark">
              {{ taskStatusLabel(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="progress" label="进度" min-width="180">
          <template #default="{ row }">
            <el-progress :percentage="row.progress || 0" :status="row.status === 'failed' ? 'exception' : undefined" />
          </template>
        </el-table-column>
        <el-table-column prop="error_msg" label="失败原因" min-width="180" show-overflow-tooltip>
          <template #default="{ row }">
            {{ formatTaskError(row.error_msg) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="120" fixed="right">
          <template #default="{ row }">
            <el-button
              v-if="row.status === 'failed'"
              type="primary"
              link
              size="small"
              @click="handleRetryTask(row)"
            >
              重试
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 上传对话框 -->
    <el-dialog
      v-model="uploadVisible"
      title="上传文件"
      width="560px"
      :close-on-click-modal="false"
      destroy-on-close
    >
      <div class="upload-form">
        <el-form label-position="top">
          <el-form-item label="目标知识库">
            <el-select
              v-model="selectedKbId"
              placeholder="请选择知识库（可选）"
              clearable
              style="width: 100%"
            >
              <el-option
                v-for="kb in kbList"
                :key="kb.id"
                :label="`${kb.name}${kb.is_public ? '（公共）' : ''}`"
                :value="kb.id"
              />
            </el-select>
            <div class="upload-tip">公共知识库所有人可读，也允许上传补充资料；私有知识库仅拥有者可维护。</div>
          </el-form-item>

          <el-form-item label="文件上传">
            <el-upload
              ref="uploadRef"
              drag
              action="#"
              :auto-upload="false"
              :limit="MAX_FILE_COUNT"
              :multiple="true"
              :show-file-list="false"
              :on-change="handleFileChange"
              :on-exceed="handleExceed"
              :before-add="beforeAdd"
              accept=".pdf,.docx,.doc,.txt,.md,.csv,.json"
              class="upload-dragger"
            >
              <el-icon :size="48" class="upload-icon"><UploadFilled /></el-icon>
              <div class="el-upload__text">
                将文件拖到此处，或 <em>点击上传</em>
              </div>
              <template #tip>
                <div class="el-upload__tip">
                  支持 PDF、Word、TXT、MD、CSV、JSON 格式，单次最多 {{ MAX_FILE_COUNT }} 个文件，单个文件不超过 50MB
                </div>
              </template>
            </el-upload>
          </el-form-item>
        </el-form>

        <div v-if="fileQueue.length > 0" class="file-queue">
          <div class="queue-title">待上传文件 ({{ fileQueue.length }}/{{ MAX_FILE_COUNT }})</div>
          <div
            v-for="(file, index) in fileQueue"
            :key="index"
            class="queue-item"
          >
            <div class="queue-item-info">
              <el-icon><Document /></el-icon>
              <span class="queue-item-name">{{ file.name }}</span>
              <span class="queue-item-size">{{ formatSize(file.size) }}</span>
            </div>
            <el-icon class="queue-item-remove" @click="removeFile(index)">
              <Close />
            </el-icon>
          </div>
        </div>
      </div>

      <template #footer>
        <el-button @click="closeUploadDialog">取消</el-button>
        <el-button
          type="primary"
          :loading="uploading"
          :disabled="fileQueue.length === 0"
          @click="confirmUpload"
        >
          开始上传
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { nextTick, ref, onMounted, onUnmounted, watch } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import {
  Plus,
  Document,
  DocumentCopy,
  Folder,
  Cpu,
  Download,
  Delete,
  UploadFilled,
  Close,
} from "@element-plus/icons-vue";
import { getFileList, uploadFiles, deleteFile, parseFile, getDownloadUrl } from "../../api/file";
import { getKbList } from "../../api/kb";
import { getTaskList, retryTask } from "../../api/task";

const loading = ref(false);
const uploading = ref(false);
const uploadVisible = ref(false);
const fileList = ref([]);
const kbList = ref([]);
const selectedKbId = ref(null);
const page = ref(1);
const pageSize = ref(10);
const total = ref(0);
const uploadRef = ref(null);
const fileQueue = ref([]);
const parsingIds = ref(new Set());
const autoParseEnabled = ref(localStorage.getItem("autoParseEnabled") === "true");
const taskLoading = ref(false);
const taskList = ref([]);
const taskPollTimer = ref(null);
const fileRefreshTick = ref(0);
const MAX_FILE_SIZE = 50 * 1024 * 1024; // 50MB
const MAX_FILE_COUNT = 10;

function isTextFile(filename) {
  const ext = filename?.split(".").pop()?.toLowerCase();
  return ["txt", "md", "csv", "json"].includes(ext);
}

function isDocFile(filename) {
  const ext = filename?.split(".").pop()?.toLowerCase();
  return ["pdf", "doc", "docx"].includes(ext);
}

function statusType(status) {
  const map = {
    uploaded: "info",
    parsing: "warning",
    chunking: "warning",
    embedding: "warning",
    indexing: "warning",
    finished: "success",
    failed: "danger",
  };
  return map[status] || "info";
}

function statusLabel(status) {
  const map = {
    uploaded: "已上传",
    parsing: "解析中",
    chunking: "切片中",
    embedding: "向量化",
    indexing: "索引中",
    pending: "待处理",
    finished: "已解析",
    failed: "失败",
  };
  return map[status] || status;
}

function taskStatusType(status) {
  const map = {
    pending: "info",
    running: "warning",
    success: "success",
    failed: "danger",
  };
  return map[status] || "info";
}

function taskStatusLabel(status) {
  const map = {
    pending: "待处理",
    running: "运行中",
    success: "成功",
    failed: "失败",
  };
  return map[status] || status;
}

function formatTaskError(message) {
  if (!message) return "—";
  const text = String(message);
  if (/batch size is invalid|larger than 25/i.test(text)) {
    return "向量化批次超过模型限制，已调整配置后可点击重试";
  }
  if (/traceback|error code|internalerror|invalidparameter|exception|sqlalchemy|pymysql/i.test(text) || text.length > 80) {
    return "处理失败，请点击重试；如多次失败再查看后端日志";
  }
  return text;
}

function formatSize(bytes) {
  if (!bytes) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  let idx = 0;
  let size = bytes;
  while (size >= 1024 && idx < units.length - 1) {
    size /= 1024;
    idx++;
  }
  return `${size.toFixed(2)} ${units[idx]}`;
}

function formatDate(dateStr) {
  if (!dateStr) return "—";
  const d = new Date(dateStr);
  return d.toLocaleString("zh-CN");
}

async function loadFiles(options = {}) {
  const { silent = false } = options;
  if (!silent) loading.value = true;
  try {
    const res = await getFileList({ page: page.value, page_size: pageSize.value });
    const data = res.data?.data || {};
    fileList.value = data.items || [];
    total.value = data.total || 0;
  } catch (err) {
    console.error("加载文件列表失败", err);
  } finally {
    if (!silent) loading.value = false;
  }
}

function hasActiveTasks() {
  return taskList.value.some((task) => ["pending", "running"].includes(task.status));
}

async function loadTasks(options = {}) {
  const { silent = false } = options;
  const hadActiveTasks = hasActiveTasks();
  if (!silent) taskLoading.value = true;
  try {
    const res = await getTaskList({ page: 1, page_size: 10 });
    const data = res.data?.data || {};
    taskList.value = data.items || [];
    if (silent && (hadActiveTasks || hasActiveTasks())) {
      fileRefreshTick.value += 1;
      if (fileRefreshTick.value % 2 === 0) {
        await loadFiles({ silent: true });
      }
    }
  } catch (err) {
    console.error("加载任务列表失败", err);
  } finally {
    if (!silent) taskLoading.value = false;
  }
}

function startTaskPolling() {
  stopTaskPolling();
  taskPollTimer.value = window.setInterval(() => {
    loadTasks({ silent: true });
  }, 2500);
}

function stopTaskPolling() {
  if (taskPollTimer.value) {
    window.clearInterval(taskPollTimer.value);
    taskPollTimer.value = null;
  }
}

async function loadKbList() {
  try {
    const res = await getKbList();
    kbList.value = res.data?.data || [];
  } catch (err) {
    console.error("加载知识库列表失败", err);
  }
}

function openUploadDialog() {
  uploadVisible.value = true;
  resetUploadState();
  selectedKbId.value = null;
  loadKbList();
  nextTick(() => uploadRef.value?.clearFiles?.());
}

function closeUploadDialog() {
  uploadVisible.value = false;
  resetUploadState();
}

function resetUploadState() {
  fileQueue.value = [];
  uploadRef.value?.clearFiles?.();
}

function clearNativeUploadList() {
  nextTick(() => uploadRef.value?.clearFiles?.());
}

function beforeAdd(file) {
  if (file.size > MAX_FILE_SIZE) {
    ElMessage.warning(`文件 "${file.name}" 超过 50MB 限制，已跳过`);
    return false;
  }
  return true;
}

function handleFileChange(uploadFile) {
  const raw = uploadFile.raw;
  if (!raw) return;
  if (raw.size > MAX_FILE_SIZE) {
    ElMessage.warning(`文件 "${raw.name}" 超过 50MB 限制`);
    clearNativeUploadList();
    return;
  }
  if (fileQueue.value.length >= MAX_FILE_COUNT) {
    ElMessage.warning(`最多只能上传 ${MAX_FILE_COUNT} 个文件`);
    clearNativeUploadList();
    return;
  }
  if (!fileQueue.value.find((f) => f.name === raw.name && f.size === raw.size)) {
    fileQueue.value.push(raw);
  }
  clearNativeUploadList();
}

function handleExceed() {
  ElMessage.warning(`单次最多上传 ${MAX_FILE_COUNT} 个文件`);
}

function removeFile(index) {
  fileQueue.value.splice(index, 1);
}

async function confirmUpload() {
  if (fileQueue.value.length === 0) {
    ElMessage.warning("请先选择文件");
    return;
  }
  uploading.value = true;
  try {
    await uploadFiles(fileQueue.value, selectedKbId.value, autoParseEnabled.value);
    ElMessage.success(autoParseEnabled.value ? "上传成功，解析任务已提交" : "上传成功，已创建待处理任务");
    uploadVisible.value = false;
    resetUploadState();
    page.value = 1;
    await loadFiles();
    await loadTasks();
  } catch (err) {
    console.error("上传失败", err);
  } finally {
    uploading.value = false;
  }
}

async function doParseFile(row) {
  parsingIds.value.add(row.id);
  try {
    await parseFile(row.id);
    ElMessage.success(`"${row.filename}" 解析任务已提交`);
    await loadTasks();
  } catch (err) {
    console.warn("解析任务提交失败", err);
  } finally {
    parsingIds.value.delete(row.id);
  }
}

async function handleRetryTask(row) {
  try {
    await retryTask(row.id);
    ElMessage.success("任务已重新提交");
    await Promise.all([loadFiles(), loadTasks()]);
  } catch (err) {
    console.error("重试任务失败", err);
  }
}

async function handleParse(row) {
  try {
    await ElMessageBox.confirm(`确定要解析文件 "${row.filename}" 吗？`, "提示", {
      confirmButtonText: "确定",
      cancelButtonText: "取消",
      type: "warning",
    });
    await doParseFile(row);
    await loadFiles();
  } catch (err) {
    if (err !== "cancel") {
      console.error("解析失败", err);
    }
  }
}

async function handleDownload(row) {
  try {
    const res = await getDownloadUrl(row.id);
    const url = res.data?.data?.download_url;
    const fileName = row.filename; // 从row里取真实文件名

    if (!url) {
      ElMessage.error("获取下载链接失败");
      return;
    }

    // 核心：用fetch获取文件流，再触发下载
    const response = await fetch(url);
    if (!response.ok) throw new Error("文件获取失败");

    const blob = await response.blob();
    const downloadUrl = window.URL.createObjectURL(blob);

    const link = document.createElement("a");
    link.href = downloadUrl;
    link.download = fileName; // 这里填真实文件名，浏览器会自动识别类型
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    window.URL.revokeObjectURL(downloadUrl);

  } catch (err) {
    console.error("下载失败", err);
    ElMessage.error("下载失败，请稍后重试");
  }
}

async function handleDelete(row) {
  try {
    await ElMessageBox.confirm(`确定要删除文件 "${row.filename}" 吗？删除后不可恢复。`, "删除确认", {
      confirmButtonText: "删除",
      cancelButtonText: "取消",
      type: "danger",
    });
    await deleteFile(row.id);
    ElMessage.success("删除成功");
    await loadFiles();
  } catch (err) {
    if (err !== "cancel") {
      console.error("删除失败", err);
    }
  }
}

function handleSizeChange(val) {
  pageSize.value = val;
  page.value = 1;
  loadFiles();
}

function handlePageChange(val) {
  page.value = val;
  loadFiles();
}

watch(autoParseEnabled, (val) => {
  localStorage.setItem("autoParseEnabled", String(val));
});

onMounted(() => {
  loadFiles();
  loadTasks();
  startTaskPolling();
});

onUnmounted(() => {
  stopTaskPolling();
});
</script>

<style scoped>
.page-container {
  padding: 8px;
}
.page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 24px;
}
.page-header h3 {
  font-size: 18px;
  font-weight: 600;
  color: var(--text);
}

.header-actions {
  display: flex;
  align-items: center;
}

.file-card {
  min-height: 500px;
}

.task-card {
  margin-top: 18px;
}

.task-card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  color: var(--text);
  font-weight: 600;
}

/* 表格浅色主题样式 */
:deep(.el-table) {
  background: #fff !important;
  --el-table-bg-color: #fff;
  --el-table-tr-bg-color: #fff;
  --el-table-header-bg-color: #fafaf8;
  --el-table-row-hover-bg-color: #f5f5f2;
  --el-table-border-color: var(--line);
  --el-table-text-color: var(--text);
  --el-table-header-text-color: var(--muted);
}

:deep(.el-table th.el-table__cell) {
  background: #fafaf8 !important;
  color: var(--muted) !important;
  border-bottom: 1px solid var(--line) !important;
}

:deep(.el-table td.el-table__cell) {
  border-bottom: 1px solid var(--line) !important;
  color: var(--text) !important;
  padding: 12px 0 !important;
}

:deep(.el-table__body tr:hover > td) {
  background: #f5f5f2 !important;
}

:deep(.el-table__empty-text) {
  color: var(--muted) !important;
}

:deep(.el-table .cell) {
  color: var(--text) !important;
}

/* 确保表格内容可见 */
:deep(.el-table__body-wrapper) {
  background: transparent !important;
}

:deep(.el-table__inner-wrapper) {
  background: transparent !important;
}

:deep(.el-table__row) {
  background: transparent !important;
}

.file-name-cell {
  display: flex;
  align-items: center;
  gap: 10px;
}
.file-icon {
  color: var(--brand);
  flex-shrink: 0;
}
.filename-text {
  color: var(--text);
}

.kb-public-tag {
  margin-left: 6px;
}

.pagination-wrapper {
  display: flex;
  justify-content: flex-end;
  margin-top: 20px;
  padding-top: 16px;
  border-top: 1px solid var(--line);
}

/* 上传对话框 */
.upload-form {
  padding: 8px 4px;
}

.upload-tip {
  margin-top: 8px;
  color: var(--muted);
  font-size: 12px;
  line-height: 1.5;
}

:deep(.upload-dragger .el-upload-dragger) {
  background: #fafaf8;
  border: 2px dashed var(--line-strong);
  border-radius: 12px;
  padding: 32px 20px;
  transition: all 0.3s ease;
}
:deep(.upload-dragger .el-upload-dragger:hover) {
  border-color: var(--brand);
  background: #f1f8f5;
}
:deep(.upload-dragger .el-upload__text) {
  color: var(--muted);
  margin-top: 12px;
}
:deep(.upload-dragger .el-upload__text em) {
  color: var(--brand);
  font-style: normal;
}
:deep(.upload-dragger .el-upload__tip) {
  color: var(--muted-2);
  margin-top: 10px;
  font-size: 12px;
  line-height: 1.5;
}
.upload-icon {
  color: var(--muted-2);
}

.file-queue {
  margin-top: 16px;
  padding: 12px;
  background: #fafaf8;
  border: 1px solid var(--line);
  border-radius: 10px;
}
.queue-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--muted);
  margin-bottom: 10px;
}
.queue-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 10px;
  border-radius: 8px;
  background: #fff;
  margin-bottom: 6px;
}
.queue-item:last-child {
  margin-bottom: 0;
}
.queue-item-info {
  display: flex;
  align-items: center;
  gap: 8px;
  overflow: hidden;
}
.queue-item-name {
  color: var(--text);
  font-size: 13px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 280px;
}
.queue-item-size {
  color: var(--muted);
  font-size: 12px;
  flex-shrink: 0;
}
.queue-item-remove {
  color: var(--muted-2);
  cursor: pointer;
  transition: color 0.2s;
  flex-shrink: 0;
}
.queue-item-remove:hover {
  color: #f56c6c;
}

.auto-parse-wrap {
  display: flex;
  align-items: center;
  margin-right: 12px;
}
.auto-parse-hint {
  font-size: 13px;
  color: var(--muted);
  margin-left: 8px;
}
.auto-parse-hint.muted {
  color: var(--muted-2);
}
</style>

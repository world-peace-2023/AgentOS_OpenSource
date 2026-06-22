<template>
  <div class="page-container">
    <div class="page-header">
      <h3>模型配置</h3>
      <el-button type="primary" :icon="Refresh" @click="loadAll">刷新</el-button>
    </div>

    <el-tabs v-model="activeTab" type="border-card" class="config-tabs">
      <!-- LLM 配置 -->
      <el-tab-pane label="大语言模型 (LLM)" name="llm">
        <div class="tab-toolbar">
          <el-alert
            v-if="llmList.length === 0"
            title="尚未配置大语言模型，RAG 聊天和智能问数功能将无法使用"
            type="warning"
            :closable="false"
            show-icon
          />
          <el-button type="primary" :icon="Plus" @click="openAddDialog('llm')">
            添加 LLM 配置
          </el-button>
        </div>

        <el-table :data="llmList" style="width: 100%" empty-text="暂无 LLM 配置">
          <el-table-column prop="provider" label="提供商" width="120">
            <template #default="{ row }">
              <el-tag :type="providerType(row.provider)" size="small" effect="dark">
                {{ providerLabel(row.provider) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="model_name" label="模型名称" min-width="160" show-overflow-tooltip />
          <el-table-column prop="base_url" label="Base URL" min-width="220" show-overflow-tooltip>
            <template #default="{ row }">
              {{ row.base_url || "默认" }}
            </template>
          </el-table-column>
          <el-table-column prop="temperature" label="Temperature" width="110" />
          <el-table-column prop="max_tokens" label="Max Tokens" width="110" />
          <el-table-column prop="is_default" label="默认" width="80">
            <template #default="{ row }">
              <el-tag v-if="row.is_default" type="success" size="small" effect="dark">是</el-tag>
              <span v-else style="color: rgba(255,255,255,0.3)">否</span>
            </template>
          </el-table-column>
          <el-table-column prop="is_active" label="启用状态" width="120">
            <template #default="{ row }">
              <el-switch
                v-model="row.is_active"
                :loading="row._activeLoading"
                :active-value="true"
                :inactive-value="false"
                @change="(value) => handleToggleActive(row, value)"
              />
              <el-tag
                class="active-state-tag"
                :type="row.is_active ? 'success' : 'info'"
                size="small"
              >
                {{ row.is_active ? "使用中" : "已停用" }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="170" fixed="right">
            <template #default="{ row }">
              <el-button
                v-if="!row.is_default"
                type="primary"
                link
                size="small"
                :loading="row._defaultLoading"
                @click="handleSetDefault(row)"
              >
                设为默认
              </el-button>
              <el-button
                type="danger"
                link
                size="small"
                :icon="Delete"
                :disabled="!canDeleteConfig(row)"
                @click="handleDelete(row)"
              >
                删除
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>

      <!-- 数据源配置 -->
      <el-tab-pane label="数据源配置" name="datasource">
        <div class="tab-toolbar">
          <el-alert
            v-if="dataSourceList.length === 0"
            title="尚未配置数据源，智能问数将无法使用"
            type="warning"
            :closable="false"
            show-icon
          />
          <el-button type="primary" :icon="Plus" @click="openAddDsDialog">
            添加数据源
          </el-button>
        </div>

        <el-table :data="dataSourceList" style="width: 100%" empty-text="暂无数据源">
          <el-table-column prop="name" label="名称" min-width="160" show-overflow-tooltip />
          <el-table-column prop="db_type" label="类型" width="120" />
          <el-table-column prop="host" label="主机" min-width="180" show-overflow-tooltip />
          <el-table-column prop="port" label="端口" width="100" />
          <el-table-column prop="database" label="数据库" min-width="140" show-overflow-tooltip />
          <el-table-column prop="description" label="描述" min-width="220" show-overflow-tooltip />
          <el-table-column label="操作" width="260" fixed="right">
            <template #default="{ row }">
              <el-button type="primary" link size="small" :loading="row._testing" @click="handleTestDataSource(row)">
                测试连接
              </el-button>
              <el-button type="primary" link size="small" :icon="Edit" @click="handleEditDataSource(row)">
                编辑
              </el-button>
              <el-button type="danger" link size="small" :icon="Delete" @click="handleDeleteDataSource(row)">
                删除
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>

      <!-- Embedding 配置 -->
      <el-tab-pane label="向量模型 (Embedding)" name="embedding">
        <div class="tab-toolbar">
          <el-alert
            v-if="embeddingList.length === 0"
            title="尚未配置向量模型，RAG 知识库检索功能将无法使用"
            type="warning"
            :closable="false"
            show-icon
          />
          <el-button type="primary" :icon="Plus" @click="openAddDialog('embedding')">
            添加 Embedding 配置
          </el-button>
        </div>

        <el-table :data="embeddingList" style="width: 100%" empty-text="暂无 Embedding 配置">
          <el-table-column prop="provider" label="提供商" width="120">
            <template #default="{ row }">
              <el-tag :type="providerType(row.provider)" size="small" effect="dark">
                {{ providerLabel(row.provider) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="model_name" label="模型名称" min-width="160" show-overflow-tooltip />
          <el-table-column prop="base_url" label="Base URL" min-width="220" show-overflow-tooltip>
            <template #default="{ row }">
              {{ row.base_url || "默认" }}
            </template>
          </el-table-column>
          <el-table-column prop="is_default" label="默认" width="80">
            <template #default="{ row }">
              <el-tag v-if="row.is_default" type="success" size="small" effect="dark">是</el-tag>
              <span v-else style="color: rgba(255,255,255,0.3)">否</span>
            </template>
          </el-table-column>
          <el-table-column prop="is_active" label="启用状态" width="120">
            <template #default="{ row }">
              <el-switch
                v-model="row.is_active"
                :loading="row._activeLoading"
                :active-value="true"
                :inactive-value="false"
                @change="(value) => handleToggleActive(row, value)"
              />
              <el-tag
                class="active-state-tag"
                :type="row.is_active ? 'success' : 'info'"
                size="small"
              >
                {{ row.is_active ? "使用中" : "已停用" }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="170" fixed="right">
            <template #default="{ row }">
              <el-button
                v-if="!row.is_default"
                type="primary"
                link
                size="small"
                :loading="row._defaultLoading"
                @click="handleSetDefault(row)"
              >
                设为默认
              </el-button>
              <el-button
                type="danger"
                link
                size="small"
                :icon="Delete"
                :disabled="!canDeleteConfig(row)"
                @click="handleDelete(row)"
              >
                删除
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>

      <el-tab-pane label="权限管理" name="permission">
        <div class="permission-panel">
          <section class="permission-card">
            <div class="permission-head">
              <div>
                <h4>资源权限</h4>
                <p>把知识库或数据源授权给其他用户读取。Agent 会自动使用当前账号可访问的资源。</p>
              </div>
              <el-button :icon="Refresh" @click="loadPermissionResources">刷新资源</el-button>
            </div>

            <el-radio-group v-model="permissionForm.resource_type" @change="handlePermissionTypeChange">
              <el-radio-button label="knowledge_base">知识库</el-radio-button>
              <el-radio-button label="data_source">数据源</el-radio-button>
            </el-radio-group>

            <el-row :gutter="12" class="permission-picker">
              <el-col :span="11">
                <el-select
                  v-model="permissionForm.resource_id"
                  filterable
                  placeholder="选择要授权的资源"
                  style="width: 100%"
                  @change="loadPermissions"
                >
                  <el-option
                    v-for="item in currentPermissionResources"
                    :key="item.id"
                    :label="item.name"
                    :value="item.id"
                    :disabled="!canManageResource(item)"
                  />
                </el-select>
              </el-col>
              <el-col :span="9">
                <el-select
                  v-model="permissionForm.grantee_user_id"
                  filterable
                  placeholder="选择被授权用户"
                  style="width: 100%"
                >
                  <el-option
                    v-for="user in userList"
                    :key="user.id"
                    :label="`${user.username}${user.email ? ' / ' + user.email : ''}`"
                    :value="user.id"
                  />
                </el-select>
              </el-col>
              <el-col :span="4">
                <el-button type="primary" :loading="permissionSubmitting" style="width: 100%" @click="handleGrantPermission">
                  授权
                </el-button>
              </el-col>
            </el-row>
          </section>

          <section class="permission-card">
            <div class="permission-head compact">
              <div>
                <h4>已授权用户</h4>
                <p>当前资源的读取权限列表。</p>
              </div>
            </div>
            <el-table :data="permissionList" v-loading="permissionLoading" empty-text="暂无授权记录">
              <el-table-column prop="username" label="用户" min-width="140" />
              <el-table-column prop="email" label="邮箱" min-width="180" show-overflow-tooltip />
              <el-table-column prop="permission" label="权限" width="90">
                <template #default="{ row }">
                  <el-tag size="small">{{ permissionLabel(row.permission) }}</el-tag>
                </template>
              </el-table-column>
              <el-table-column prop="created_at" label="授权时间" min-width="160" />
              <el-table-column label="操作" width="90" fixed="right">
                <template #default="{ row }">
                  <el-button type="danger" link size="small" @click="handleRevokePermission(row)">撤销</el-button>
                </template>
              </el-table-column>
            </el-table>
          </section>
        </div>
      </el-tab-pane>

      <!-- Reranker 配置 -->
      <!-- <el-tab-pane label="重排序模型 (Reranker)" name="reranker">
        <div class="tab-toolbar">
          <el-alert
            v-if="rerankerList.length === 0"
            title="尚未配置重排序模型，RAG 检索结果将不会进行重排序优化"
            type="warning"
            :closable="false"
            show-icon
          />
          <el-button type="primary" :icon="Plus" @click="openAddDialog('reranker')">
            添加 Reranker 配置
          </el-button>
        </div>

        <el-table :data="rerankerList" style="width: 100%" empty-text="暂无 Reranker 配置">
          <el-table-column prop="provider" label="提供商" width="120">
            <template #default="{ row }">
              <el-tag :type="providerType(row.provider)" size="small" effect="dark">
                {{ providerLabel(row.provider) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="model_name" label="模型名称" min-width="160" show-overflow-tooltip />
          <el-table-column prop="base_url" label="Base URL" min-width="220" show-overflow-tooltip>
            <template #default="{ row }">
              {{ row.base_url || "默认" }}
            </template>
          </el-table-column>
          <el-table-column prop="is_default" label="默认" width="80">
            <template #default="{ row }">
              <el-tag v-if="row.is_default" type="success" size="small" effect="dark">是</el-tag>
              <span v-else style="color: rgba(255,255,255,0.3)">否</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="120" fixed="right">
            <template #default="{ row }">
              <el-button type="danger" link size="small" :icon="Delete" @click="handleDelete(row)">
                删除
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane> -->
    </el-tabs>

    <!-- 添加/编辑数据源弹窗 -->
    <el-dialog
      v-model="dsDialogVisible"
      width="720px"
      class="datasource-dialog"
      :close-on-click-modal="false"
      destroy-on-close
    >
      <template #header>
        <div class="ds-dialog-header">
          <div>
            <span class="ds-dialog-eyebrow">{{ dsEditingId ? "编辑连接" : "新增连接" }}</span>
            <h3>{{ dsDialogTitle }}</h3>
            <p>用于智能问数自动生成 SQL，并执行安全的只读查询。</p>
          </div>
          <span class="ds-type-pill">{{ dsTypeLabel }}</span>
        </div>
      </template>

      <div class="ds-safe-note">
        <strong>连接建议</strong>
        <span>推荐使用只读数据库账号，避免给智能问数开放写入、删除或结构变更权限。</span>
      </div>

      <el-form ref="dsFormRef" :model="dsForm" :rules="dsRules" label-position="top" class="ds-form">
        <section class="ds-form-section">
          <div class="ds-section-title">
            <span>01</span>
            <div>
              <h4>基础信息</h4>
              <p>给这个连接起一个清晰的名字，方便后续授权和识别。</p>
            </div>
          </div>
          <div class="ds-form-grid">
            <el-form-item label="数据源名称" prop="name">
              <el-input v-model="dsForm.name" placeholder="例如：测试库 MySQL" maxlength="50" />
            </el-form-item>

            <el-form-item label="数据库类型" prop="db_type">
              <el-select v-model="dsForm.db_type" placeholder="请选择数据库类型" style="width: 100%">
                <el-option label="MySQL" value="mysql" />
                <el-option label="PostgreSQL" value="postgresql" />
                <el-option label="DM（达梦）" value="dm" />
                <el-option label="SQLite" value="sqlite" />
                <el-option label="SQL Server" value="mssql" />
                <el-option label="Oracle" value="oracle" />
              </el-select>
            </el-form-item>
          </div>
        </section>

        <section class="ds-form-section">
          <div class="ds-section-title">
            <span>02</span>
            <div>
              <h4>连接信息</h4>
              <p>填写数据库所在地址，系统会用这些信息建立查询连接。</p>
            </div>
          </div>
          <div class="ds-form-grid host-grid">
            <el-form-item label="主机地址" prop="host">
              <el-input v-model="dsForm.host" placeholder="例如：localhost 或 IP 地址" />
            </el-form-item>

            <el-form-item label="端口" prop="port">
              <el-input-number v-model="dsForm.port" :min="1" :max="65535" style="width: 100%" />
            </el-form-item>
          </div>
        </section>

        <section class="ds-form-section">
          <div class="ds-section-title">
            <span>03</span>
            <div>
              <h4>认证与库</h4>
              <p>指定账号、密码和要访问的数据库范围。</p>
            </div>
          </div>
          <div class="ds-form-grid">
            <el-form-item label="用户名" prop="username">
              <el-input v-model="dsForm.username" placeholder="数据库用户名" />
            </el-form-item>

            <el-form-item label="密码" prop="password">
              <el-input v-model="dsForm.password" type="password" show-password placeholder="数据库密码" />
            </el-form-item>

            <el-form-item label="数据库名" prop="database">
              <el-input v-model="dsForm.database" placeholder="要连接的数据库名称" />
            </el-form-item>

            <el-form-item label="Schema（可选）">
              <el-input v-model="dsForm.schema" placeholder="如 dm、postgresql 可填写 schema" />
            </el-form-item>
          </div>
        </section>

        <section class="ds-form-section">
          <div class="ds-section-title">
            <span>04</span>
            <div>
              <h4>补充说明</h4>
              <p>说明这个数据源包含什么数据，能帮助管理员后续授权。</p>
            </div>
          </div>
          <el-form-item label="描述（可选）" class="ds-description-item">
            <el-input
              v-model="dsForm.description"
              type="textarea"
              :rows="3"
              placeholder="例如：包含客户、订单、产品和销售测试数据，仅用于智能问数演示"
              maxlength="200"
              show-word-limit
            />
          </el-form-item>
        </section>
      </el-form>

      <template #footer>
        <div class="ds-dialog-footer">
          <span>测试通过后再保存，会更稳妥。</span>
          <div class="ds-footer-actions">
            <el-button @click="dsDialogVisible = false">取消</el-button>
            <el-button :loading="dsTesting" @click="handleTestBeforeSubmit">
              测试连接
            </el-button>
            <el-button type="primary" :loading="dsSubmitting" @click="handleSubmitDataSource">
              {{ dsEditingId ? "保存" : "添加" }}
            </el-button>
          </div>
        </div>
      </template>
    </el-dialog>

    <!-- 添加配置弹窗 -->
    <el-dialog
      v-model="dialogVisible"
      :title="dialogTitle"
      width="540px"
      :close-on-click-modal="false"
      destroy-on-close
    >
      <el-form ref="formRef" :model="form" :rules="dynamicRules" label-position="top">
        <el-form-item label="连接方式" prop="provider">
          <el-radio-group v-model="form.provider">
            <el-radio-button label="openai">OpenAI API</el-radio-button>
            <el-radio-button label="qwen">通义千问</el-radio-button>
            <el-radio-button label="ollama">Ollama 本地</el-radio-button>
            <el-radio-button label="vllm">vLLM 本地</el-radio-button>
          </el-radio-group>
        </el-form-item>

        <el-form-item label="模型名称" prop="model_name">
          <el-input v-model="form.model_name" placeholder="例如: gpt-4o, qwen-turbo, llama3" />
        </el-form-item>

        <el-form-item label="Base URL" prop="base_url">
          <el-input v-model="form.base_url" :placeholder="baseUrlPlaceholder" />
        </el-form-item>

        <el-form-item v-if="needApiKey" label="API Key" prop="api_key">
          <el-input v-model="form.api_key" type="password" show-password placeholder="请输入 API Key" />
        </el-form-item>

        <el-row v-if="activeTab === 'llm'" :gutter="16">
          <el-col :span="12">
            <el-form-item label="Temperature">
              <el-slider v-model="form.temperature" :min="0" :max="2" :step="0.1" show-stops />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="Max Tokens">
              <el-input-number v-model="form.max_tokens" :min="1" :max="32768" :step="100" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>

        <el-form-item>
          <el-checkbox v-model="form.is_default">设为默认配置</el-checkbox>
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="handleSubmit">
          添加
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted, computed } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import { Plus, Delete, Refresh, Edit } from "@element-plus/icons-vue";
import {
  getConfigList,
  createConfig,
  deleteConfig,
  toggleConfigActive,
  setConfigDefault,
} from "../../api/config";
import {
  createDataSource,
  updateDataSource,
  getDataSourceList as getText2sqlDataSourceList,
  deleteDataSource,
  testDataSource,
  testDataSourceRaw,
} from "../../api/text2sql";
import { getKnowledgeBaseList } from "../../api/kb";
import { getUserList } from "../../api/login";
import { getMyMenuPermissions, getPermissionList, grantPermission, revokePermission } from "../../api/permission";

const activeTab = ref("llm");
const llmList = ref([]);
const embeddingList = ref([]);
const rerankerList = ref([]);
const dataSourceList = ref([]);
const knowledgeBaseList = ref([]);
const userList = ref([]);
const permissionList = ref([]);
const permissionLoading = ref(false);
const permissionSubmitting = ref(false);
const isAdmin = ref(false);
const dialogVisible = ref(false);
const dsDialogVisible = ref(false);
const submitting = ref(false);
const dsSubmitting = ref(false);
const dsTesting = ref(false);
const dsEditingId = ref(null);
const formRef = ref(null);
const dsFormRef = ref(null);

const dsDialogTitle = computed(() => {
  return dsEditingId.value ? "编辑数据源" : "添加数据源";
});

const dsTypeLabel = computed(() => {
  const map = {
    mysql: "MySQL",
    postgresql: "PostgreSQL",
    dm: "DM 达梦",
    sqlite: "SQLite",
    mssql: "SQL Server",
    oracle: "Oracle",
  };
  return map[dsForm.value.db_type] || "数据库";
});

const form = ref({
  provider: "qwen",
  model_name: "",
  api_key: "",
  base_url: "",
  temperature: 0.7,
  max_tokens: 4096,
  is_default: true,
});

const dsForm = ref({
  name: "",
  db_type: "mysql",
  host: "localhost",
  port: 3306,
  username: "",
  password: "",
  database: "",
  schema: "",
  description: "",
});

const permissionForm = ref({
  resource_type: "knowledge_base",
  resource_id: null,
  grantee_user_id: null,
});

const currentPermissionResources = computed(() => {
  return permissionForm.value.resource_type === "knowledge_base"
    ? knowledgeBaseList.value
    : dataSourceList.value;
});

const manageablePermissionResources = computed(() => {
  if (isAdmin.value) return currentPermissionResources.value;
  return currentPermissionResources.value.filter((item) => item.is_owner !== false);
});

const dsRules = {
  name: [{ required: true, message: "请输入数据源名称", trigger: "blur" }],
  db_type: [{ required: true, message: "请选择数据库类型", trigger: "change" }],
  host: [{ required: true, message: "请输入主机地址", trigger: "blur" }],
  port: [{ required: true, message: "请输入端口", trigger: "blur" }],
  username: [{ required: true, message: "请输入用户名", trigger: "blur" }],
  password: [{ required: true, message: "请输入密码", trigger: "blur" }],
  database: [{ required: true, message: "请输入数据库名", trigger: "blur" }],
};

const baseUrlPlaceholder = computed(() => {
  const map = {
    openai: "https://api.openai.com/v1",
    qwen: "https://dashscope.aliyuncs.com/compatible-mode/v1",
    ollama: "http://localhost:11434/v1",
    vllm: "http://localhost:8000/v1",
  };
  return map[form.value.provider] || "";
});

const needApiKey = computed(() => {
  return ["openai", "qwen"].includes(form.value.provider);
});

const dynamicRules = computed(() => {
  const rules = {
    provider: [{ required: true, message: "请选择连接方式", trigger: "change" }],
    model_name: [{ required: true, message: "请输入模型名称", trigger: "blur" }],
    base_url: [{ required: true, message: "请输入 Base URL", trigger: "blur" }],
  };
  if (needApiKey.value) {
    rules.api_key = [{ required: true, message: "请输入 API Key", trigger: "blur" }];
  }
  return rules;
});

const dialogTitle = computed(() => {
  const map = {
    llm: "大语言模型 (LLM)",
    embedding: "向量模型 (Embedding)",
    reranker: "重排序模型 (Reranker)",
  };
  const typeLabel = map[activeTab.value] || "模型";
  return `添加 ${typeLabel} 配置`;
});

function providerLabel(provider) {
  const map = {
    openai: "OpenAI",
    qwen: "通义千问",
    ollama: "Ollama",
    vllm: "vLLM",
  };
  return map[provider] || provider;
}

function providerType(provider) {
  const map = {
    openai: "",
    qwen: "success",
    ollama: "warning",
    vllm: "info",
  };
  return map[provider] || "info";
}

function getModelList(configType) {
  const map = {
    llm: llmList.value,
    embedding: embeddingList.value,
    reranker: rerankerList.value,
  };
  return map[configType] || [];
}

function normalizeActiveState(configType, activeId) {
  getModelList(configType).forEach((item) => {
    item.is_active = item.id === activeId;
  });
}

function canDeleteConfig(row) {
  return !row.is_default && getModelList(row.config_type).length > 1;
}

function permissionLabel(value) {
  const map = { read: "读取", write: "读写", admin: "管理" };
  return map[value] || value;
}

async function loadAll() {
  await loadCurrentPermissions();
  await Promise.all([
    loadList("llm"),
    loadList("embedding"),
    loadList("reranker"),
    loadDataSources(),
    loadPermissionResources(),
  ]);
}

async function loadCurrentPermissions() {
  try {
    const res = await getMyMenuPermissions();
    isAdmin.value = Boolean(res.data?.data?.is_admin);
  } catch {
    isAdmin.value = false;
  }
}

function canManageResource(item) {
  return isAdmin.value || item?.is_owner !== false;
}

async function loadPermissionResources() {
  try {
    const [kbRes, userRes] = await Promise.all([
      getKnowledgeBaseList(),
      getUserList(),
    ]);
    knowledgeBaseList.value = kbRes.data?.data || [];
    userList.value = userRes.data?.data || [];
    if (
      !permissionForm.value.resource_id ||
      !manageablePermissionResources.value.some((item) => item.id === permissionForm.value.resource_id)
    ) {
      const first = manageablePermissionResources.value[0];
      permissionForm.value.resource_id = first?.id || null;
    }
    if (permissionForm.value.resource_id) {
      await loadPermissions();
    }
  } catch (err) {
    console.error("加载权限资源失败", err);
  }
}

async function loadDataSources() {
  try {
    const res = await getText2sqlDataSourceList();
    dataSourceList.value = res.data?.data || [];
  } catch (err) {
    console.error("加载数据源失败", err);
  }
}

function handlePermissionTypeChange() {
  const first = manageablePermissionResources.value[0];
  permissionForm.value.resource_id = first?.id || null;
  permissionList.value = [];
  if (permissionForm.value.resource_id) loadPermissions();
}

async function loadPermissions() {
  if (!permissionForm.value.resource_id) return;
  permissionLoading.value = true;
  try {
    const res = await getPermissionList(
      permissionForm.value.resource_type,
      permissionForm.value.resource_id
    );
    permissionList.value = res.data?.data || [];
  } catch (err) {
    permissionList.value = [];
    console.error("加载授权列表失败", err);
  } finally {
    permissionLoading.value = false;
  }
}

async function handleGrantPermission() {
  if (!permissionForm.value.resource_id || !permissionForm.value.grantee_user_id) {
    ElMessage.warning("请选择资源和被授权用户");
    return;
  }
  permissionSubmitting.value = true;
  try {
    await grantPermission(permissionForm.value.resource_type, permissionForm.value.resource_id, {
      grantee_user_id: permissionForm.value.grantee_user_id,
      permission: "read",
    });
    ElMessage.success("授权成功");
    permissionForm.value.grantee_user_id = null;
    await loadPermissions();
  } catch (err) {
    console.error("授权失败", err);
  } finally {
    permissionSubmitting.value = false;
  }
}

async function handleRevokePermission(row) {
  try {
    await ElMessageBox.confirm(`确定撤销 ${row.username} 的访问权限吗？`, "撤销授权", {
      confirmButtonText: "撤销",
      cancelButtonText: "取消",
      type: "warning",
    });
    await revokePermission(row.id);
    ElMessage.success("已撤销授权");
    await loadPermissions();
  } catch (err) {
    if (err !== "cancel") {
      console.error("撤销授权失败", err);
    }
  }
}

async function loadList(configType) {
  try {
    const res = await getConfigList(configType);
    const list = res.data?.data || [];
    if (configType === "llm") {
      llmList.value = list;
    } else if (configType === "embedding") {
      embeddingList.value = list;
    } else if (configType === "reranker") {
      rerankerList.value = list;
    }
  } catch (err) {
    console.error(`加载 ${configType} 配置失败`, err);
  }
}

function openAddDialog(configType) {
  activeTab.value = configType;
  const defaultModelMap = {
    llm: "qwen2:7b-32k",
    embedding: "bge-m3:latest",
    reranker: "bge-reranker-base",
  };
  form.value = {
    provider: "ollama",
    model_name: defaultModelMap[configType] || "",
    api_key: "",
    base_url: "http://localhost:11434/v1",
    temperature: 0.7,
    max_tokens: 4096,
    is_default: true,
  };
  dialogVisible.value = true;
}

function openAddDsDialog() {
  dsEditingId.value = null;
  dsForm.value = {
    name: "",
    db_type: "mysql",
    host: "localhost",
    port: 3306,
    username: "",
    password: "",
    database: "",
    schema: "",
    description: "",
  };
  dsDialogVisible.value = true;
}

function handleEditDataSource(row) {
  dsEditingId.value = row.id;
  dsForm.value = {
    name: row.name,
    db_type: row.db_type,
    host: row.host,
    port: row.port,
    username: row.username,
    password: row.password,
    database: row.database,
    schema: row.schema_name || row.schema || "",
    description: row.description || "",
  };
  dsDialogVisible.value = true;
}

async function handleSubmit() {
  const valid = await formRef.value?.validate().catch(() => false);
  if (!valid) return;

  submitting.value = true;
  try {
    const payload = { ...form.value };
    // 本地部署模式不需要 API Key
    if (!needApiKey.value) {
      payload.api_key = "sk-no-key-required";
    }
    await createConfig(activeTab.value, payload);
    ElMessage.success("添加成功");
    dialogVisible.value = false;
    await loadList(activeTab.value);
  } catch (err) {
    console.error("添加失败", err);
  } finally {
    submitting.value = false;
  }
}

async function handleToggleActive(row, value) {
  row._activeLoading = true;
  if (value) {
    normalizeActiveState(row.config_type, row.id);
  }
  try {
    await toggleConfigActive(row.id, value);
    await loadList(row.config_type);
    ElMessage.success(value ? "已启用，其他同类模型已自动停用" : "已更新启用状态");
  } catch (err) {
    row.is_active = !value;
    await loadList(row.config_type);
    console.error("更新启用状态失败", err);
  } finally {
    row._activeLoading = false;
  }
}

async function handleSetDefault(row) {
  try {
    if (row.config_type === "embedding") {
      await ElMessageBox.confirm(
        "切换默认向量模型后，已有知识库需要重新向量化，否则检索结果可能不准确。确定继续吗？",
        "切换向量模型",
        { confirmButtonText: "继续切换", cancelButtonText: "取消", type: "warning" }
      );
    }

    row._defaultLoading = true;
    await setConfigDefault(row.id);
    ElMessage.success("已设为默认配置");
    await loadList(row.config_type);
  } catch (err) {
    if (err !== "cancel") {
      console.error("设置默认配置失败", err);
    }
  } finally {
    row._defaultLoading = false;
  }
}

async function handleTestDataSource(row) {
  row._testing = true;
  try {
    const res = await testDataSource(row.id);
    if (res.data?.code === 200) {
      ElMessage.success(res.data?.msg || "连接成功");
    } else {
      ElMessage.error(res.data?.msg || "连接失败");
    }
  } catch (err) {
    ElMessage.error(err.response?.data?.msg || "测试连接失败");
  } finally {
    row._testing = false;
  }
}

async function handleTestBeforeSubmit() {
  const valid = await dsFormRef.value?.validate().catch(() => false);
  if (!valid) return;

  dsTesting.value = true;
  try {
    const res = await testDataSourceRaw(dsForm.value);
    if (res.data?.code === 200) {
      ElMessage.success(res.data?.msg || "连接成功");
    } else {
      ElMessage.error(res.data?.msg || "连接失败");
    }
  } catch (err) {
    ElMessage.error(err.response?.data?.msg || "测试连接失败");
  } finally {
    dsTesting.value = false;
  }
}

async function handleSubmitDataSource() {
  const valid = await dsFormRef.value?.validate().catch(() => false);
  if (!valid) return;

  dsSubmitting.value = true;
  try {
    if (dsEditingId.value) {
      await updateDataSource(dsEditingId.value, dsForm.value);
      ElMessage.success("数据源更新成功");
    } else {
      await createDataSource(dsForm.value);
      ElMessage.success("数据源添加成功");
    }
    dsDialogVisible.value = false;
    await loadDataSources();
  } catch (err) {
    console.error(dsEditingId.value ? "更新数据源失败" : "添加数据源失败", err);
  } finally {
    dsSubmitting.value = false;
  }
}

async function handleDeleteDataSource(row) {
  try {
    await ElMessageBox.confirm(
      `确定要删除数据源 "${row.name}" 吗？`,
      "删除确认",
      { confirmButtonText: "删除", cancelButtonText: "取消", type: "danger" }
    );
    await deleteDataSource(row.id);
    ElMessage.success("删除成功");
    await loadDataSources();
  } catch (err) {
    if (err !== "cancel") {
      console.error("删除失败", err);
    }
  }
}

async function handleDelete(row) {
  if (row.is_default) {
    ElMessage.warning("当前使用中的配置不能删除");
    return;
  }
  if (getModelList(row.config_type).length <= 1) {
    ElMessage.warning("至少保留一个模型配置，不能删除最后一个配置");
    return;
  }

  try {
    await ElMessageBox.confirm(
      `确定要删除配置 "${row.model_name}" 吗？`,
      "删除确认",
      { confirmButtonText: "删除", cancelButtonText: "取消", type: "warning" }
    );
    await deleteConfig(row.id);
    ElMessage.success("删除成功");
    await loadAll();
  } catch (err) {
    if (err !== "cancel") {
      console.error("删除失败", err);
    }
  }
}

onMounted(() => {
  loadAll();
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
  color: #fff;
}

.config-tabs {
  background: transparent !important;
  border: none !important;
}
:deep(.config-tabs .el-tabs__header) {
  background: rgba(255, 255, 255, 0.02) !important;
  border-bottom: 1px solid rgba(255, 255, 255, 0.06) !important;
}
:deep(.config-tabs .el-tabs__item) {
  color: rgba(255, 255, 255, 0.55) !important;
}
:deep(.config-tabs .el-tabs__item.is-active) {
  color: #409eff !important;
  background: rgba(64, 158, 255, 0.08) !important;
}
:deep(.config-tabs .el-tabs__content) {
  padding: 20px 0 0 0 !important;
}

.tab-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
  gap: 16px;
}
.tab-toolbar .el-alert {
  flex: 1;
}

.active-state-tag {
  margin-left: 10px;
  vertical-align: middle;
}

.permission-panel {
  display: grid;
  gap: 16px;
}

.permission-card {
  padding: 18px;
  border: 1px solid var(--app-border);
  border-radius: 18px;
  background: #ffffff;
}

.permission-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 16px;
}

.permission-head.compact {
  margin-bottom: 10px;
}

.permission-head h4 {
  margin: 0;
  color: var(--app-text);
  font-size: 16px;
}

.permission-head p {
  margin: 6px 0 0;
  color: var(--app-text-muted);
  font-size: 13px;
  line-height: 1.6;
}

.permission-picker {
  margin-top: 14px;
}

/* Element Plus 深色表格覆盖 */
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
.page-container {
  color: var(--app-text);
}

.page-header h3 {
  color: var(--app-text) !important;
  font-weight: 700;
  letter-spacing: -0.02em;
}

.config-tabs {
  overflow: hidden;
  background: rgba(255, 255, 255, 0.86) !important;
  border: 1px solid var(--app-border) !important;
  border-radius: 20px;
  box-shadow: var(--app-shadow-soft);
}

:deep(.config-tabs .el-tabs__header) {
  margin: 0 !important;
  background: #ffffff !important;
  border-bottom: 1px solid var(--app-border) !important;
}

:deep(.config-tabs .el-tabs__item) {
  color: var(--app-text-muted) !important;
}

:deep(.config-tabs .el-tabs__item.is-active) {
  background: var(--app-brand-soft) !important;
  color: var(--app-brand-deep) !important;
}

:deep(.config-tabs .el-tabs__content) {
  padding: 20px !important;
  background: #fbfbf8;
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

:deep(.datasource-dialog) {
  overflow: hidden;
  border-radius: 24px;
  background: #f8f7f2;
  box-shadow: 0 24px 70px rgba(22, 24, 29, 0.18);
}

:deep(.datasource-dialog .el-dialog__header) {
  margin: 0;
  padding: 0;
}

:deep(.datasource-dialog .el-dialog__headerbtn) {
  top: 20px;
  right: 20px;
  width: 34px;
  height: 34px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.76);
  border: 1px solid rgba(219, 216, 205, 0.85);
}

:deep(.datasource-dialog .el-dialog__body) {
  padding: 16px 22px 18px;
}

:deep(.datasource-dialog .el-dialog__footer) {
  padding: 0;
}

.ds-dialog-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 18px;
  padding: 24px 28px 22px;
  background:
    radial-gradient(circle at 14% 10%, rgba(16, 163, 127, 0.14), transparent 30%),
    linear-gradient(135deg, #ffffff 0%, #f6f4ec 100%);
  border-bottom: 1px solid var(--app-border);
}

.ds-dialog-eyebrow {
  display: inline-flex;
  align-items: center;
  height: 24px;
  padding: 0 10px;
  border-radius: 999px;
  background: var(--app-brand-soft);
  color: var(--app-brand-deep);
  font-size: 12px;
  font-weight: 700;
}

.ds-dialog-header h3 {
  margin: 12px 0 6px;
  color: var(--app-text);
  font-size: 22px;
  font-weight: 750;
  letter-spacing: -0.03em;
}

.ds-dialog-header p {
  margin: 0;
  color: var(--app-text-muted);
  font-size: 13px;
  line-height: 1.6;
}

.ds-type-pill {
  flex: 0 0 auto;
  margin-right: 34px;
  padding: 8px 13px;
  border-radius: 999px;
  border: 1px solid rgba(16, 163, 127, 0.22);
  background: #ffffff;
  color: var(--app-brand-deep);
  font-size: 13px;
  font-weight: 700;
  box-shadow: 0 8px 22px rgba(16, 163, 127, 0.08);
}

.ds-safe-note {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 14px;
  padding: 12px 14px;
  border: 1px solid rgba(16, 163, 127, 0.18);
  border-radius: 16px;
  background: #eef8f4;
  color: var(--app-text-muted);
  font-size: 13px;
}

.ds-safe-note strong {
  color: var(--app-brand-deep);
  white-space: nowrap;
}

.ds-form {
  display: grid;
  gap: 12px;
}

.ds-form-section {
  padding: 16px;
  border: 1px solid var(--app-border);
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.84);
}

.ds-section-title {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  margin-bottom: 14px;
}

.ds-section-title > span {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  border-radius: 11px;
  background: #f0eee7;
  color: var(--app-text-muted);
  font-size: 12px;
  font-weight: 800;
}

.ds-section-title h4 {
  margin: 0;
  color: var(--app-text);
  font-size: 15px;
  font-weight: 750;
}

.ds-section-title p {
  margin: 4px 0 0;
  color: var(--app-text-soft);
  font-size: 12px;
  line-height: 1.5;
}

.ds-form-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 14px;
}

.ds-form-grid.host-grid {
  grid-template-columns: minmax(0, 1fr) 180px;
}

.ds-description-item {
  margin-bottom: 0;
}

:deep(.datasource-dialog .el-form-item) {
  margin-bottom: 0;
}

:deep(.datasource-dialog .el-form-item__label) {
  color: var(--app-text-muted);
  font-size: 13px;
  font-weight: 700;
}

:deep(.datasource-dialog .el-input__wrapper),
:deep(.datasource-dialog .el-textarea__inner) {
  border-radius: 12px;
  box-shadow: 0 0 0 1px #e5e1d8 inset;
}

:deep(.datasource-dialog .el-input__wrapper:hover),
:deep(.datasource-dialog .el-textarea__inner:hover) {
  box-shadow: 0 0 0 1px #d7d2c8 inset;
}

.ds-dialog-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 16px 22px;
  border-top: 1px solid var(--app-border);
  background: rgba(255, 255, 255, 0.9);
}

.ds-dialog-footer > span {
  color: var(--app-text-soft);
  font-size: 13px;
}

.ds-footer-actions {
  display: flex;
  align-items: center;
  gap: 10px;
}

@media (max-width: 760px) {
  :deep(.datasource-dialog) {
    width: calc(100vw - 24px) !important;
  }

  .ds-dialog-header,
  .ds-dialog-footer {
    flex-direction: column;
    align-items: stretch;
  }

  .ds-type-pill {
    width: fit-content;
    margin-right: 0;
  }

  .ds-form-grid,
  .ds-form-grid.host-grid {
    grid-template-columns: 1fr;
  }

  .ds-footer-actions {
    justify-content: flex-end;
    flex-wrap: wrap;
  }
}
</style>

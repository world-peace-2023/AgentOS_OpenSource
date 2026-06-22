<template>
  <div class="home-page">
    <section class="hero-panel">
      <div class="hero-copy">
        <p class="eyebrow">AgentOS</p>
        <h1>今天想分析什么？</h1>
        <p class="hero-desc">
          当前系统已接入统一 Agent、RAG 检索增强、智能问数、Wiki 知识、权限治理、审计和反馈闭环。
        </p>
        <div class="hero-actions">
          <el-button type="primary" size="large" @click="$router.push('/home/agent')">进入智能问答</el-button>
          <el-button size="large" @click="$router.push('/home/chat')">打开智能对话</el-button>
          <el-button size="large" @click="$router.push('/home/wiki')">维护 Wiki</el-button>
        </div>
      </div>
      <div class="hero-prompts">
        <button v-for="item in promptCards" :key="item" @click="$router.push('/home/agent')">
          {{ item }}
        </button>
      </div>
    </section>

    <section class="metrics-grid" v-loading="statsLoading">
      <article v-for="item in metricCards" :key="item.label" class="metric-card">
        <div :class="['metric-icon', item.tone]">
          <el-icon><component :is="item.icon" /></el-icon>
        </div>
        <span>{{ item.label }}</span>
        <strong>{{ item.value }}</strong>
        <em>{{ item.hint }}</em>
      </article>
    </section>

    <section class="system-grid">
      <div class="system-left-stack">
        <article class="feature-card">
          <div class="card-title">
            <span>当前能力地图</span>
            <el-tag effect="plain" type="success">Phase 4+</el-tag>
          </div>
          <div class="capability-map">
            <div v-for="item in capabilityMap" :key="item.title" class="capability-item">
              <strong>{{ item.title }}</strong>
              <span>{{ item.desc }}</span>
            </div>
          </div>
        </article>

        <article class="feature-card">
          <div class="card-title">
            <span>快捷行动</span>
          </div>
          <div class="quick-actions">
            <button v-for="item in quickActions" :key="item.label" @click="$router.push(item.path)">
              <el-icon><component :is="item.icon" /></el-icon>
              <span>{{ item.label }}</span>
            </button>
          </div>
        </article>
      </div>

      <article class="feature-card activity-card">
        <div class="card-title">
          <span>最近动态</span>
        </div>
        <div class="activity-scroll" v-loading="activityLoading">
          <el-timeline v-if="activities.length > 0">
            <el-timeline-item
              v-for="(act, index) in activities"
              :key="index"
              :timestamp="formatTime(act.time)"
              :type="activityType(act.type)"
            >
              <div class="timeline-content">{{ act.title }}</div>
            </el-timeline-item>
          </el-timeline>
          <el-empty v-else description="暂无动态" :image-size="64" />
        </div>
      </article>
    </section>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import {
  ChatDotRound,
  Collection,
  Connection,
  DataAnalysis,
  DocumentChecked,
  FolderOpened,
  Notebook,
  Setting,
} from "@element-plus/icons-vue";
import { getDashboardStats, getRecentActivities } from "../../api/dashboard";
import { getMyMenuPermissions } from "../../api/permission";

const stats = ref({});
const activities = ref([]);
const statsLoading = ref(false);
const activityLoading = ref(false);
const permissionMap = ref({});

const metricCards = computed(() => [
  { label: "知识库", value: stats.value.kb_count || 0, hint: "可检索知识空间", icon: Collection, tone: "green" },
  { label: "文件", value: stats.value.file_count || 0, hint: "进入处理管道", icon: FolderOpened, tone: "blue" },
  { label: "对话", value: stats.value.message_count || 0, hint: "问答与智能对话记录", icon: ChatDotRound, tone: "cyan" },
  { label: "已完成", value: stats.value.success_task_count || 0, hint: "已完成文档处理", icon: DocumentChecked, tone: "green" },
  { label: "失败任务", value: stats.value.failed_task_count || 0, hint: "可重试处理", icon: Connection, tone: "red" },
  { label: "数据库", value: stats.value.data_source_count || 0, hint: "已连接数据源", icon: DataAnalysis, tone: "blue" },
]);

const capabilityMap = [
  { title: "统一 Agent", desc: "自动判断走智能对话、RAG、Wiki 或智能问数，并保留运行轨迹。" },
  { title: "高质量 RAG", desc: "混合检索、上下文质量评分、引用追踪和离线测评能力。" },
  { title: "安全问数", desc: "只读 SQL、行数限制、危险语句拦截、耗时和审计记录。" },
  { title: "权限治理", desc: "菜单、资源、模型配置和管理能力按账号权限控制。" },
];

const promptCards = [
  "总结知识库里的核心结论",
  "解释某个 Wiki 术语或流程",
  "查询业务数据并解释变化",
  "根据引用来源生成可追溯回答",
];

const quickActions = computed(() =>
  [
    { key: "agent", label: "智能问答", path: "/home/agent", icon: Connection },
    { key: "chat", label: "智能对话", path: "/home/chat", icon: ChatDotRound },
    { key: "file", label: "文件管理", path: "/home/file", icon: FolderOpened },
    { key: "knowledge", label: "知识库", path: "/home/knowledge", icon: Collection },
    { key: "wiki", label: "Wiki 知识", path: "/home/wiki", icon: Notebook },
    { key: "text2sql", label: "智能问数", path: "/home/text2sql", icon: DataAnalysis },
    { key: "dictionary", label: "数据字典", path: "/home/dictionary", icon: DocumentChecked },
    { key: "config", label: "模型配置", path: "/home/config", icon: Setting },
  ].filter((item) => permissionMap.value[item.key])
);

async function loadPermissions() {
  try {
    const res = await getMyMenuPermissions();
    permissionMap.value = res.data?.data?.permissions || {};
  } catch {
    permissionMap.value = {};
  }
}

function formatTime(dateStr) {
  if (!dateStr) return "刚刚";
  const d = new Date(dateStr);
  const now = new Date();
  const diffMs = now - d;
  const diffMins = Math.floor(diffMs / 60000);
  const diffHours = Math.floor(diffMs / 3600000);
  const diffDays = Math.floor(diffMs / 86400000);

  if (diffMins < 1) return "刚刚";
  if (diffMins < 60) return `${diffMins} 分钟前`;
  if (diffHours < 24) return `${diffHours} 小时前`;
  if (diffDays < 7) return `${diffDays} 天前`;
  return d.toLocaleDateString("zh-CN");
}

function activityType(type) {
  const map = {
    file: "primary",
    kb: "success",
    chat: "warning",
  };
  return map[type] || "info";
}

async function loadStats() {
  statsLoading.value = true;
  try {
    const res = await getDashboardStats();
    stats.value = res.data?.data || {};
  } finally {
    statsLoading.value = false;
  }
}

async function loadActivities() {
  activityLoading.value = true;
  try {
    const res = await getRecentActivities();
    activities.value = res.data?.data?.activities || [];
  } finally {
    activityLoading.value = false;
  }
}

onMounted(() => {
  loadPermissions();
  loadStats();
  loadActivities();
});
</script>

<style scoped>
.home-page {
  display: grid;
  gap: 18px;
  width: 100%;
  max-width: none;
  margin: 0;
}

.hero-panel {
  min-height: 260px;
  display: grid;
  grid-template-columns: minmax(520px, 760px) 360px;
  justify-content: center;
  gap: clamp(72px, 8vw, 128px);
  padding: 36px;
  border: 1px solid var(--app-border);
  border-radius: 24px;
  background: #fff;
  overflow: hidden;
}

.eyebrow {
  margin: 0 0 12px;
  color: var(--app-brand);
  font-size: 12px;
  font-weight: 800;
  letter-spacing: 0.16em;
  text-transform: uppercase;
}

.hero-copy h1 {
  max-width: 720px;
  margin: 0;
  color: var(--app-text);
  font-size: clamp(34px, 5vw, 56px);
  line-height: 1.08;
  letter-spacing: -0.035em;
}

.hero-desc {
  max-width: 680px;
  margin: 18px 0 0;
  color: var(--app-text-muted);
  font-size: 15px;
  line-height: 1.8;
}

.hero-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-top: 26px;
}

.hero-prompts {
  display: grid;
  gap: 10px;
  align-content: center;
}

.hero-prompts button {
  min-height: 54px;
  padding: 0 16px;
  border: 1px solid var(--app-border);
  border-radius: 14px;
  color: var(--app-text);
  background: #fafaf8;
  text-align: left;
  cursor: pointer;
}

.hero-prompts button:hover {
  background: var(--app-panel-muted);
}

.metrics-grid {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 16px;
}

.metric-card,
.feature-card {
  border: 1px solid var(--app-border);
  border-radius: 16px;
  background: #fff;
}

.metric-card {
  min-height: 150px;
  padding: 18px;
}

.metric-icon {
  width: 44px;
  height: 44px;
  display: grid;
  place-items: center;
  border-radius: 14px;
  margin-bottom: 18px;
}

.metric-icon.green { color: var(--app-brand); background: #e8f5f1; }
.metric-icon.blue { color: #2563eb; background: #eef4ff; }
.metric-icon.cyan { color: #0891b2; background: #ecfeff; }
.metric-icon.amber { color: #a16207; background: #fff7e6; }
.metric-icon.red { color: #fff; background: var(--app-danger); }

.metric-card span,
.metric-card em {
  display: block;
  color: var(--app-text-muted);
  font-size: 13px;
  font-style: normal;
}

.metric-card strong {
  display: block;
  margin: 4px 0;
  color: var(--app-text);
  font-size: 30px;
  font-weight: 900;
}

.system-grid {
  display: grid;
  grid-template-columns: 1.1fr 0.9fr;
  align-items: stretch;
  gap: 16px;
}

.system-left-stack {
  display: grid;
  gap: 16px;
  min-width: 0;
}

.feature-card {
  padding: 18px;
}

.card-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
  color: var(--app-text);
  font-weight: 800;
}

.capability-map {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.capability-item,
.quick-actions button {
  border: 1px solid var(--app-border);
  border-radius: 18px;
  background: #fafaf8;
}

.capability-item {
  min-height: 128px;
  padding: 18px;
}

.capability-item strong,
.capability-item span {
  display: block;
}

.capability-item strong {
  color: var(--app-text);
  font-size: 18px;
}

.capability-item span {
  margin-top: 10px;
  color: var(--app-text-muted);
  line-height: 1.6;
}

.timeline-content {
  color: var(--app-text);
  font-size: 14px;
}

.activity-card {
  min-height: 0;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.activity-scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding-right: 8px;
}

.activity-scroll :deep(.el-timeline) {
  padding-left: 6px;
}

.activity-scroll::-webkit-scrollbar {
  width: 8px;
}

.activity-scroll::-webkit-scrollbar-thumb {
  border-radius: 999px;
  background: #d9d5cd;
}

.activity-scroll::-webkit-scrollbar-track {
  background: transparent;
}

.quick-actions {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
}

.quick-actions button {
  min-height: 62px;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 0 14px;
  color: var(--app-text);
  cursor: pointer;
}

.quick-actions button:hover {
  color: var(--app-text);
  border-color: var(--app-border-strong);
  background: var(--app-panel-muted);
}

.quick-actions .el-icon {
  color: var(--app-brand);
  font-size: 19px;
}

@media (max-width: 1080px) {
  .hero-panel,
  .system-grid {
    grid-template-columns: 1fr;
  }

  .metrics-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 720px) {
  .hero-panel {
    padding: 22px;
  }

  .metrics-grid,
  .capability-map,
  .quick-actions {
    grid-template-columns: 1fr;
  }
}
</style>

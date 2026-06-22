<template>
  <div class="agent-workbench">
    <aside class="agent-rail">
      <div class="rail-top">
        <div>
          <span>问答记录</span>
          <strong>{{ conversations.length }}</strong>
        </div>
        <el-button circle size="small" :icon="Plus" @click="createNewConversation" />
      </div>

      <div class="rail-list" v-loading="convLoading">
        <button
          v-for="conv in conversations"
          :key="conv.id"
          :class="['rail-item', { active: currentConvId === conv.id }]"
          @click="switchConversation(conv.id)"
        >
          <span>{{ conv.title || `任务 ${conv.id}` }}</span>
          <el-dropdown trigger="click" @command="(cmd) => handleConvCommand(cmd, conv)">
            <el-icon class="rail-more" @click.stop><MoreFilled /></el-icon>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="delete" :icon="Delete">删除</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </button>
        <el-empty v-if="!convLoading && conversations.length === 0" description="还没有任务" :image-size="68" />
      </div>
    </aside>

    <main class="agent-stage">
      <header class="stage-header">
        <div>
          <p class="eyebrow">Smart Q&A</p>
          <h1>智能问答：自动理解问题并查找知识</h1>
          <span>{{ routeHint }}</span>
        </div>
        <div class="status-stack">
          <el-tag :type="streaming ? 'warning' : 'success'">{{ runStatus }}</el-tag>
          <small>{{ selectedContextLabel }}</small>
        </div>
      </header>

      <section ref="messagesRef" class="message-stream" v-loading="msgLoading">
        <div v-if="messages.length === 0 && !streaming" class="opening-card">
          <div class="opening-mark">
            <el-icon><Connection /></el-icon>
          </div>
          <h2>直接提问，系统自动判断怎么答</h2>
          <p>无需手动选择知识库或数据库。系统只基于当前账号已授权的 Wiki、知识库文档和数据源回答；没有可用数据时会明确说明不能回答。</p>
          <div class="prompt-row">
            <button v-for="item in promptStarters" :key="item" @click="inputMessage = item">
              {{ item }}
            </button>
          </div>
        </div>

        <div
          v-for="msg in messages"
          :key="msg.id"
          :class="['message-row', msg.role === 'user' ? 'user' : 'assistant']"
        >
          <div class="avatar">
            <el-icon><component :is="msg.role === 'user' ? UserFilled : Cpu" /></el-icon>
          </div>
          <div class="bubble">
            <template v-if="parseText2SqlMessage(msg.content)">
              <div class="agent-sql-card">
                <div class="question-bar">
                  <el-icon><UserFilled /></el-icon>
                  <span class="question-text">{{ parseText2SqlMessage(msg.content).question || "智能问数查询" }}</span>
                </div>

                <div v-if="parseText2SqlMessage(msg.content).sql" class="section-block sql-block">
                  <div class="block-header">
                    <span class="block-title">生成 SQL</span>
                    <el-button
                      type="primary"
                      link
                      size="small"
                      :icon="CopyDocument"
                      @click="copySql(parseText2SqlMessage(msg.content).sql)"
                    >
                      复制
                    </el-button>
                  </div>
                  <pre class="sql-pre">{{ parseText2SqlMessage(msg.content).sql }}</pre>
                </div>

                <div
                  v-if="hasText2SqlChartData(parseText2SqlMessage(msg.content).result)"
                  class="section-block chart-block"
                >
                  <div class="block-header">
                    <span class="block-title">图表展示</span>
                    <el-select
                      :model-value="getAgentChartType(msg.id)"
                      size="small"
                      style="width: 104px"
                      @change="(value) => setAgentChartType(msg.id, value)"
                    >
                      <el-option label="自动" value="auto" />
                      <el-option label="柱状图" value="bar" />
                      <el-option label="折线图" value="line" />
                      <el-option label="饼图" value="pie" />
                    </el-select>
                  </div>
                  <div :id="agentChartDomId(msg.id)" class="agent-chart-container"></div>
                </div>

                <div v-if="getText2SqlRows(parseText2SqlMessage(msg.content).result).length" class="section-block table-block">
                  <div class="block-header">
                    <span class="block-title">查询结果</span>
                    <span class="total-count">共 {{ getText2SqlRowCount(parseText2SqlMessage(msg.content).result) }} 条</span>
                  </div>
                  <div class="table-wrapper">
                    <el-table
                      :data="getText2SqlRows(parseText2SqlMessage(msg.content).result).slice(0, 80)"
                      size="small"
                      style="width: 100%"
                      border
                    >
                      <el-table-column
                        v-for="key in getText2SqlColumns(parseText2SqlMessage(msg.content).result)"
                        :key="key"
                        :prop="key"
                        :label="key"
                        min-width="120"
                        show-overflow-tooltip
                      />
                    </el-table>
                  </div>
                  <div v-if="getText2SqlRows(parseText2SqlMessage(msg.content).result).length > 80" class="table-tip">
                    仅预览前 80 条，完整结果请在智能问数查询记录中查看。
                  </div>
                </div>

                <div v-if="getText2SqlRows(parseText2SqlMessage(msg.content).result).length" class="section-block summary-block">
                  <div class="block-header">
                    <span class="block-title">内容分析</span>
                    <el-button
                      v-if="!parseText2SqlMessage(msg.content).summary"
                      type="primary"
                      size="small"
                      :loading="analyzingMessageId === msg.id"
                      :disabled="!parseText2SqlMessage(msg.content).query_id"
                      @click="handleAgentAnalyze(msg)"
                    >
                      生成数据分析
                    </el-button>
                  </div>
                  <div
                    v-if="parseText2SqlMessage(msg.content).summary"
                    class="summary-body"
                    v-html="renderSummary(parseText2SqlMessage(msg.content).summary)"
                  ></div>
                  <div v-else class="analysis-empty">
                    已先返回数据库查询结果。如需趋势、异常和建议，可点击右侧按钮生成分析。
                  </div>
                </div>
              </div>
            </template>
            <div v-else class="markdown-body" v-html="renderMarkdown(msg.content)"></div>
            <time>{{ formatTime(msg.created_at) }}</time>
          </div>
        </div>

        <div v-if="streaming" class="message-row assistant">
          <div class="avatar">
            <el-icon><Cpu /></el-icon>
          </div>
          <div class="bubble live">
            <div class="run-steps">
              <span :class="{ active: runPhase === 'routing' }">理解问题</span>
              <span :class="{ active: runPhase === 'retrieving' }">检索查询</span>
              <span :class="{ active: runPhase === 'generating' }">生成回答</span>
            </div>
            <div class="markdown-body" v-html="renderMarkdown(streamContent || '正在组织回答...')"></div>
            <i class="cursor" />
          </div>
        </div>
      </section>

      <footer class="composer">
        <div class="composer-row">
          <el-input
            v-model="inputMessage"
            type="textarea"
            :rows="2"
            resize="none"
            :disabled="streaming"
            placeholder="描述你要解决的问题，系统会自动选择能力。Shift + Enter 换行"
            @keydown.enter.prevent="handleEnter"
          />
          <el-button
            type="primary"
            :icon="Promotion"
            :loading="streaming"
            :disabled="!inputMessage.trim()"
            @click="sendMessage"
          >
            运行
          </el-button>
        </div>
      </footer>
    </main>

    <aside class="agent-dock">
      <section class="dock-card hero-card">
        <div class="dock-title">
          <el-icon><Connection /></el-icon>
          <span>回答方式</span>
        </div>
        <div class="mode-pill">
          <strong>自动编排</strong>
          <span>文档问答、Wiki 知识和智能问数由系统自动判断；不会在无数据时自由聊天。</span>
        </div>
      </section>

      <section class="dock-card">
        <div class="dock-title">
          <el-icon><Collection /></el-icon>
          <span>权限上下文</span>
        </div>
        <div class="resource-line">
          <span>知识库</span>
          <strong>{{ kbList.length }} 个可用</strong>
        </div>
        <div class="resource-line">
          <span>数据源</span>
          <strong>{{ dataSourceList.length }} 个可用</strong>
        </div>
        <p class="dock-note">资源由当前账号权限决定，前台不再要求用户手动选择。</p>
      </section>

      <section class="dock-card">
        <div class="dock-title">
          <el-icon><DocumentChecked /></el-icon>
          <span>执行脉络</span>
        </div>
        <div v-if="plannerSummary || plannerTools.length" class="planner-result">
          <span class="planner-eyebrow">规划结果</span>
          <strong>{{ plannerSummary || "已完成路线规划" }}</strong>
          <div v-if="plannerTools.length" class="planner-tools">
            <span v-for="tool in plannerTools" :key="tool">{{ tool }}</span>
          </div>
        </div>
        <div class="trace-list" @wheel.stop>
          <div v-for="item in traceItems" :key="item.id" class="trace-item">
            <span>{{ item.label }}</span>
            <strong>{{ item.value }}</strong>
          </div>
        </div>
        <el-button class="feedback-button" :disabled="!lastRunId" @click="openCurrentFeedback">
          反馈这次回答
        </el-button>
      </section>

      <section class="dock-card references-card">
        <div class="dock-title">
          <div class="dock-title-main">
            <el-icon><Tickets /></el-icon>
            <span>引用来源</span>
          </div>
          <div v-if="references.length" class="reference-actions">
            <span>{{ references.length }} 条</span>
            <button @click.stop="openReferenceDrawer()">查看全部</button>
          </div>
        </div>
        <div class="reference-list" @wheel.stop>
          <article
            v-for="item in references"
            :key="item.index || item.chunk_id || item.entry_id || item.data_source_id"
            class="reference-item"
            @click="openReferenceDrawer(item)"
          >
            <div class="reference-head">
              <strong>[{{ item.index || "-" }}] {{ referenceTitle(item) }}</strong>
            </div>
          </article>
          <el-empty
            v-if="references.length === 0"
            :description="lastIntent === '文档问答' ? '未命中文档片段' : '暂无引用'"
            :image-size="48"
          />
        </div>
      </section>
    </aside>

    <el-drawer
      v-model="referenceDrawerVisible"
      class="reference-drawer"
      title="引用来源详情"
      size="800px"
      append-to-body
    >
      <div class="reference-detail-shell">
        <aside class="reference-detail-list">
          <button
            v-for="item in references"
            :key="referenceKey(item)"
            :class="['reference-detail-tab', { active: referenceKey(item) === selectedReferenceKey }]"
            @click="selectedReferenceKey = referenceKey(item)"
          >
            <strong>[{{ item.index || "-" }}] {{ referenceTitle(item) }}</strong>
            <span>{{ shortReferenceMeta(item) }}</span>
          </button>
        </aside>

        <section v-if="selectedReference" class="reference-detail-main">
          <div class="reference-detail-header">
            <div>
              <span class="reference-detail-eyebrow">{{ selectedReference.source_label || "知识库片段" }}</span>
              <h3>{{ referenceTitle(selectedReference) }}</h3>
            </div>
          </div>

          <div class="reference-detail-meta">
            <span v-if="selectedReference.heading_path">章节：{{ selectedReference.heading_path }}</span>
            <span v-if="selectedReference.retrieval_sources?.length">召回：{{ selectedReference.retrieval_sources.join(" + ") }}</span>
            <span v-if="typeof selectedReference.rerank_score === 'number'">重排评分：{{ selectedReference.rerank_score.toFixed(3) }}</span>
            <span v-if="selectedReference.page_num">第 {{ selectedReference.page_num }} 页</span>
            <span v-if="selectedReference.chunk_id">Chunk #{{ selectedReference.chunk_id }}</span>
          </div>
          <p v-if="typeof selectedReference.rerank_score === 'number'" class="reference-score-tip">
            重排评分用于表示模型二次排序时的匹配强弱，仅作为引用排序参考，不代表答案准确率。
          </p>

          <div v-if="selectedReference.tables?.length" class="reference-detail-tables">
            <div v-for="table in selectedReference.tables" :key="table.table_name" class="dock-source-table">
              <strong>{{ table.table_name }}</strong>
              <p>{{ table.table_comment || "本次查询候选表" }}</p>
              <div v-if="table.columns?.length" class="dock-source-columns">
                <span v-for="col in table.columns" :key="col.name">{{ col.name }}</span>
              </div>
            </div>
          </div>

          <div v-if="selectedReference.snippet" class="reference-detail-content">
            {{ selectedReference.snippet }}
          </div>
          <el-empty v-else description="这条引用暂无可展示片段" :image-size="64" />
        </section>
      </div>
    </el-drawer>

    <el-dialog v-model="feedbackVisible" title="这次回答怎么样？" width="460px">
      <el-form label-position="top">
        <el-form-item label="评分">
          <el-rate v-model="feedbackForm.rating" />
        </el-form-item>
        <el-form-item label="如果意图判断错了，可以标一下">
          <el-select v-model="feedbackForm.correct_intent" clearable placeholder="选择正确意图" style="width: 100%">
            <el-option label="文档问答" value="rag" />
            <el-option label="Wiki 知识" value="wiki" />
            <el-option label="智能问数" value="text2sql" />
            <el-option label="无可用数据" value="no_data" />
          </el-select>
        </el-form-item>
        <el-form-item label="补充说明">
          <el-input v-model="feedbackForm.reason" type="textarea" :rows="3" placeholder="哪里不准、缺了什么、正确答案是什么" />
        </el-form-item>
        <el-form-item label="如果想修改问题或查询口径，可以写在这里">
          <el-input
            v-model="feedbackForm.corrected_answer"
            type="textarea"
            :rows="3"
            placeholder="例如：应该查询 test_products 和 test_sales_orders，按 product_code 关联，并按毛利排序"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="feedbackVisible = false">取消</el-button>
        <el-button type="primary" @click="submitFeedback">提交反馈</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";
import * as echarts from "echarts";
import {
  Collection,
  Connection,
  CopyDocument,
  Cpu,
  Delete,
  DocumentChecked,
  MoreFilled,
  Plus,
  Promotion,
  Tickets,
  UserFilled,
} from "@element-plus/icons-vue";
import {
  createAgentConversation,
  deleteAgentConversation,
  getAgentConversations,
  getAgentMessages,
  getAgentStreamChatUrl,
} from "../../api/agent";
import { getKbList } from "../../api/kb";
import { getWikiEntries } from "../../api/wiki";
import { analyzeQuery, getDataSourceList } from "../../api/text2sql";
import { checkConfigStatus } from "../../api/config";
import { createFeedback } from "../../api/feedback";
import {
  buildText2SqlChartOption,
  formatText2SqlRows,
  getText2SqlColumns,
  getText2SqlRowCount,
  hasText2SqlChartData,
} from "../../utils/text2sqlResult";

const router = useRouter();
const conversations = ref([]);
const currentConvId = ref(null);
const messages = ref([]);
const inputMessage = ref("");
const streamContent = ref("");
const streaming = ref(false);
const convLoading = ref(false);
const msgLoading = ref(false);
const messagesRef = ref(null);
const llmConfigured = ref(false);
const kbList = ref([]);
const dataSourceList = ref([]);
const wikiCount = ref(0);
const selectedKbId = ref(null);
const selectedDataSourceId = ref(null);
const lastIntent = ref("等待问题");
const runPhase = ref("routing");
const traceItems = ref([
  { id: "intent", label: "处理", value: "等待问题" },
  { id: "conversation", label: "会话", value: "-" },
  { id: "latency", label: "耗时", value: "-" },
]);
const plannerSummary = ref("");
const plannerTools = ref([]);
const references = ref([]);
const referenceDrawerVisible = ref(false);
const selectedReferenceKey = ref("");
const lastRunId = ref(null);
const analyzingMessageId = ref(null);
const feedbackVisible = ref(false);
const feedbackForm = ref({ rating: 5, correct_intent: "", reason: "", corrected_answer: "" });
const agentChartTypes = ref({});
const agentChartInstances = new Map();
const TEXT2SQL_MESSAGE_PREFIX = "__AGENT_TEXT2SQL_RESULT__";

const promptStarters = [
  "总结当前知识库里最重要的结论",
  "公司如何放年假？请优先基于 Wiki 回答",
  "帮我查询最近订单的关键变化",
  "检查最近失败的文档任务可能是什么原因",
];

const selectedContextLabel = computed(() => {
  const parts = [];
  if (kbList.value.length) parts.push(`知识库 ${kbList.value.length}`);
  if (wikiCount.value) parts.push(`Wiki ${wikiCount.value}`);
  if (dataSourceList.value.length) parts.push(`数据源 ${dataSourceList.value.length}`);
  return parts.length ? parts.join(" · ") : "未发现可用外部上下文";
});

const routeHint = computed(() => {
  if (kbList.value.length || wikiCount.value || dataSourceList.value.length) return "已接入权限范围内的资源，Agent 会自动判断下一步。";
  return "当前未发现授权数据，Agent 会在无法回答时明确说明原因。";
});

const runStatus = computed(() => (streaming.value ? "运行中" : lastIntent.value));
const selectedReference = computed(() =>
  references.value.find((item) => referenceKey(item) === selectedReferenceKey.value) || references.value[0] || null
);

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function renderInlineMarkdown(text) {
  return escapeHtml(text)
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/`([^`]+)`/g, "<code>$1</code>");
}

function renderMarkdown(content) {
  return String(content || "")
    .split(/\r?\n/)
    .map((line) => {
      if (!line.trim()) return "";
      if (/^#{1,3}\s+/.test(line)) {
        const level = Math.min(line.match(/^#+/)?.[0].length || 3, 3);
        return `<h${level}>${renderInlineMarkdown(line.replace(/^#{1,3}\s+/, ""))}</h${level}>`;
      }
      if (/^\s*[-*]\s+/.test(line)) return `<p class="md-list">• ${renderInlineMarkdown(line.replace(/^\s*[-*]\s+/, ""))}</p>`;
      if (/^\s*\d+\.\s+/.test(line)) return `<p class="md-list">${renderInlineMarkdown(line)}</p>`;
      return `<p>${renderInlineMarkdown(line)}</p>`;
    })
    .join("");
}

function parseText2SqlMessage(content) {
  const text = String(content || "");
  if (!text.startsWith(TEXT2SQL_MESSAGE_PREFIX)) return null;
  try {
    const parsed = JSON.parse(text.slice(TEXT2SQL_MESSAGE_PREFIX.length));
    return parsed?.type === "text2sql" ? parsed : null;
  } catch {
    return null;
  }
}

function renderSummary(summary) {
  return renderMarkdown(summary)
    .replace(/<p>#{4}\s*(.*?)<\/p>/g, '<h4 class="summary-h4">$1</h4>')
    .replace(/<strong>/g, '<strong class="summary-strong">');
}

function getText2SqlRows(rawResult) {
  return formatText2SqlRows(rawResult);
}

function agentChartDomId(messageId) {
  return `agent-chart-${String(messageId).replace(/[^a-zA-Z0-9_-]/g, "-")}`;
}

function getAgentChartType(messageId) {
  return agentChartTypes.value[messageId] || "auto";
}

function setAgentChartType(messageId, chartType) {
  agentChartTypes.value = { ...agentChartTypes.value, [messageId]: chartType };
  renderAgentChartByMessageId(messageId);
}

function getText2SqlSourceTables(payload) {
  const direct = payload?.source?.tables;
  if (Array.isArray(direct) && direct.length) return direct;
  const candidates = payload?.selection_trace?.candidate_tables;
  return Array.isArray(candidates) ? candidates : [];
}

function buildText2SqlDockReference(payload) {
  if (!payload) return null;
  const source = payload.source || {};
  const tables = getText2SqlSourceTables(payload);
  const tableNames = tables.map((item) => item.table_name).filter(Boolean);
  const rowCount = getText2SqlRowCount(payload.result);
  return {
    index: 1,
    source_label: "Text2SQL",
    title: "结构化数据查询",
    data_source_id: source.data_source_id,
    data_source_name: source.data_source_name,
    db_type: source.db_type,
    database: source.database,
    tables,
    table_names: tableNames,
    heading_path: payload.sql,
    snippet: `记录 #${payload.query_id || "-"}；行数 ${rowCount}${tableNames.length ? `；候选表：${tableNames.join("、")}` : ""}`,
  };
}

function applyText2SqlDockState(payload) {
  if (!payload) return;
  const source = payload.source || {};
  const rowCount = getText2SqlRowCount(payload.result);
  references.value = [buildText2SqlDockReference(payload)].filter(Boolean);
  lastIntent.value = "智能问数";
  traceItems.value = [
    { id: "source", label: "来源", value: source.data_source_name || "已授权数据源" },
    { id: "record", label: "查询记录", value: payload.query_id ? `#${payload.query_id}` : "-" },
    { id: "rows", label: "结果行数", value: `${rowCount} 条` },
    { id: "latency", label: "耗时", value: formatDuration(payload.execution_time_ms) },
  ];
}

function syncDockFromLatestMessage() {
  const latestText2Sql = [...messages.value]
    .reverse()
    .map((msg) => parseText2SqlMessage(msg.content))
    .find(Boolean);
  if (latestText2Sql) applyText2SqlDockState(latestText2Sql);
}

function latestText2SqlPayload() {
  return [...messages.value]
    .reverse()
    .map((msg) => parseText2SqlMessage(msg.content))
    .find(Boolean);
}

function renderAgentChartByMessageId(messageId) {
  const msg = messages.value.find((item) => item.id === messageId);
  const payload = parseText2SqlMessage(msg?.content);
  const dom = document.getElementById(agentChartDomId(messageId));
  if (!dom || !payload?.result || !hasText2SqlChartData(payload.result)) return;
  const option = buildText2SqlChartOption(payload.result, getAgentChartType(messageId));
  if (!option) return;
  const oldInstance = agentChartInstances.get(messageId);
  if (oldInstance) oldInstance.dispose();
  const instance = echarts.init(dom);
  instance.setOption(option);
  agentChartInstances.set(messageId, instance);
  setTimeout(() => instance.resize(), 80);
}

async function renderAgentCharts() {
  await nextTick();
  requestAnimationFrame(() => {
    messages.value.forEach((msg) => {
      const payload = parseText2SqlMessage(msg.content);
      if (payload?.result && hasText2SqlChartData(payload.result)) {
        renderAgentChartByMessageId(msg.id);
      }
    });
  });
}

function disposeAgentCharts() {
  agentChartInstances.forEach((instance) => instance.dispose());
  agentChartInstances.clear();
}

async function copySql(sql) {
  try {
    await navigator.clipboard.writeText(sql || "");
    ElMessage.success("SQL 已复制");
  } catch {
    ElMessage.error("复制失败，请手动选择复制");
  }
}

async function handleAgentAnalyze(msg) {
  const payload = parseText2SqlMessage(msg?.content);
  if (!payload?.query_id || analyzingMessageId.value) return;
  analyzingMessageId.value = msg.id;
  try {
    const res = await analyzeQuery(payload.query_id);
    const summary = res.data?.data?.summary || "";
    const nextPayload = { ...payload, summary };
    msg.content = TEXT2SQL_MESSAGE_PREFIX + JSON.stringify(nextPayload);
    applyText2SqlDockState(nextPayload);
    ElMessage.success("数据分析已生成");
    await renderAgentCharts();
  } catch (err) {
    console.error("生成分析失败", err);
    ElMessage.error(normalizeAgentError(err.response?.data?.msg || err.message));
  } finally {
    analyzingMessageId.value = null;
  }
}

function formatTime(dateStr) {
  if (!dateStr) return "";
  return new Date(dateStr).toLocaleString("zh-CN", {
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function formatDuration(ms) {
  const value = Number(ms || 0);
  if (!value) return "-";
  if (value < 1000) return `${value} ms`;
  const seconds = value / 1000;
  if (seconds < 60) return `${seconds.toFixed(seconds >= 10 ? 1 : 2)} 秒`;
  const minutes = Math.floor(seconds / 60);
  const restSeconds = Math.round(seconds % 60);
  return `${minutes} 分 ${restSeconds} 秒`;
}

function buildPayload(content) {
  return {
    conversation_id: currentConvId.value,
    message: content,
    conversation_type: "agent",
  };
}

function intentLabel(intent) {
  const map = {
    chat: "无可用数据",
    no_data: "无可用数据",
    rag: "文档问答",
    wiki: "Wiki 知识",
    text2sql: "智能问数",
    auto: "自动编排",
  };
  return map[intent] || intent || "完成";
}

function plannerToolLabel(tool) {
  const map = {
    Planner: "规划器",
    RAG: "知识库文档",
    Wiki: "Wiki 知识",
    Text2SQL: "智能问数",
    Synthesizer: "综合生成",
    Presenter: "结果展示",
    Guard: "数据校验",
    rag: "知识库文档",
    wiki: "Wiki 知识",
    text2sql: "智能问数",
    synthesize: "综合生成",
    no_data: "无可用数据",
  };
  return map[tool] || tool;
}

function updatePlannerResult(plan = null, intent = "") {
  if (!plan || !Array.isArray(plan.steps)) {
    plannerSummary.value = "";
    plannerTools.value = [];
    return;
  }
  const toolSet = new Set();
  plan.steps.forEach((step) => {
    const raw = step.tool || step.key;
    const label = plannerToolLabel(raw);
    if (label && !["规划器", "结果展示"].includes(label)) toolSet.add(label);
  });
  const tools = [...toolSet];
  plannerTools.value = tools;
  if (plan.mode === "multi_step" || intent === "collaboration") {
    plannerSummary.value = `需要 ${tools.length || 2} 个能力协同处理`;
  } else if (tools.length) {
    plannerSummary.value = `优先使用：${tools.join("、")}`;
  } else {
    plannerSummary.value = plan.summary || "已完成路线规划";
  }
}

function referenceTitle(item) {
  if (item.source_label === "Text2SQL") {
    return `智能问数：${item.data_source_name || item.title || "数据源"}`;
  }
  if (item.source_label === "Wiki" || item.entry_id) {
    return `Wiki：${item.title || item.file_name || item.entry_id}`;
  }
  return item.file_name || item.title || `文件 ${item.file_id || item.chunk_id || "-"}`;
}

function referenceKey(item) {
  return String(item.index || item.chunk_id || item.entry_id || item.data_source_id || item.file_id || "");
}

function shortReferenceMeta(item) {
  const parts = [];
  if (item.source_label) parts.push(item.source_label);
  if (item.page_num) parts.push(`第 ${item.page_num} 页`);
  if (typeof item.rerank_score === "number") parts.push(`重排评分 ${item.rerank_score.toFixed(3)}`);
  return parts.join(" · ") || "知识库片段";
}

function openReferenceDrawer(item = null) {
  if (!references.value.length) return;
  selectedReferenceKey.value = referenceKey(item || references.value[0]);
  referenceDrawerVisible.value = true;
}

function updateTrace(meta = {}) {
  const trace = meta.trace || {};
  references.value = Array.isArray(meta.references) ? meta.references : [];
  selectedReferenceKey.value = references.value.length ? referenceKey(references.value[0]) : "";
  lastRunId.value = trace.run_id || null;
  lastIntent.value = intentLabel(meta.intent || trace.intent || "完成");
  if (Array.isArray(meta.plan?.steps) && meta.plan.steps.length) {
    updatePlannerResult(meta.plan, meta.intent || trace.intent);
    const statusLabel = {
      completed: "已完成",
      running: "执行中",
      pending: "待执行",
      failed: "失败",
      empty: "无命中",
    };
    traceItems.value = meta.plan.steps.map((step, index) => ({
      id: step.key || `step-${index}`,
      label: step.label || step.tool || `步骤 ${index + 1}`,
      value: statusLabel[step.status] || step.tool || "待执行",
    }));
    traceItems.value.push(
      { id: "conversation", label: "会话", value: meta.conversation_id || currentConvId.value || "-" },
      { id: "run", label: "Run", value: trace.run_id || "-" },
      { id: "latency", label: "耗时", value: formatDuration(trace.elapsed_ms) }
    );
    return;
  }
  if (!meta.trace && !meta.conversation_id) {
    updatePlannerResult(null);
  }
  traceItems.value = [
    { id: "intent", label: "处理", value: lastIntent.value },
    { id: "conversation", label: "会话", value: meta.conversation_id || currentConvId.value || "-" },
    { id: "run", label: "Run", value: trace.run_id || "-" },
    { id: "latency", label: "耗时", value: formatDuration(trace.elapsed_ms) },
  ];
}

function normalizeAgentError(raw) {
  const text = String(raw || "回答生成失败").trim();
  const bracketError = text.match(/^\[(?:错误|error)\s*:\s*(.*?)\]\s*$/i);
  const message = (bracketError ? bracketError[1] : text.replace(/^\[(?:错误|error)\s*:\s*/i, "")).trim();
  if (/timeout|timed out|exceeded|ECONNABORTED/i.test(message)) {
    return "模型响应超时，请稍后重试；如果问题较大，可以先缩小范围或拆成几个小问题。";
  }
  if (/sqlalchemy|sqlalche\.me|parameters:|psycopg|database|OperationalError|ProgrammingError/i.test(message)) {
    return "知识检索暂时失败，请稍后重试；如果刚升级过系统，请先确认数据库迁移已执行完成。";
  }
  return message || "回答生成失败";
}

function getAuthHeaders() {
  const token = localStorage.getItem("token");
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function submitFeedback() {
  try {
    await createFeedback({
      conversation_id: currentConvId.value,
      run_id: lastRunId.value,
      rating: feedbackForm.value.rating,
      correct_intent: feedbackForm.value.correct_intent || null,
      corrected_answer: feedbackForm.value.corrected_answer || null,
      reason: feedbackForm.value.reason || null,
    });
    ElMessage.success("感谢反馈，后续优化会用上它");
    feedbackVisible.value = false;
    feedbackForm.value = { rating: 5, correct_intent: "", reason: "", corrected_answer: "" };
  } catch (err) {
    console.error("提交反馈失败", err);
  }
}

function openCurrentFeedback() {
  const payload = lastIntent.value === "智能问数" ? latestText2SqlPayload() : null;
  feedbackForm.value = payload
    ? {
        rating: 4,
        correct_intent: "text2sql",
        reason: "智能问数结果需要调整。",
        corrected_answer: payload.question ? `原问题：${payload.question}\n建议修改为：` : "",
      }
    : { rating: 5, correct_intent: "", reason: "", corrected_answer: "" };
  feedbackVisible.value = true;
}

async function loadConfigStatus() {
  try {
    const res = await checkConfigStatus();
    llmConfigured.value = Boolean(res.data?.data?.llm?.configured);
  } catch {
    llmConfigured.value = false;
  }
}

async function loadResources() {
  const [kbRes, dsRes, wikiRes] = await Promise.allSettled([
    getKbList(),
    getDataSourceList(),
    getWikiEntries({ status: "published", page: 1, page_size: 1 }),
  ]);
  if (kbRes.status === "fulfilled") {
    kbList.value = kbRes.value.data?.data || [];
    selectedKbId.value = kbList.value[0]?.id || null;
  }
  if (dsRes.status === "fulfilled") {
    dataSourceList.value = dsRes.value.data?.data || [];
    selectedDataSourceId.value = dataSourceList.value[0]?.id || null;
  }
  if (wikiRes.status === "fulfilled") {
    wikiCount.value = wikiRes.value.data?.data?.total || 0;
  }
}

async function loadConversations() {
  convLoading.value = true;
  try {
    const res = await getAgentConversations({ conversation_type: "agent" });
    const payload = res.data?.data || {};
    conversations.value = Array.isArray(payload.items) ? payload.items : [];
  } finally {
    convLoading.value = false;
  }
}

async function loadMessages(convId) {
  if (!convId) return;
  msgLoading.value = true;
  try {
    const res = await getAgentMessages(convId);
    const payload = res.data?.data || {};
    messages.value = Array.isArray(payload.messages) ? payload.messages : [];
    await nextTick();
    await renderAgentCharts();
    syncDockFromLatestMessage();
    scrollToBottom();
  } finally {
    msgLoading.value = false;
  }
}

async function createNewConversation() {
  try {
    const res = await createAgentConversation({ kb_id: selectedKbId.value, conversation_type: "agent" });
    const conv = res.data?.data || {};
    if (conv.id) {
      currentConvId.value = conv.id;
      messages.value = [];
      await loadConversations();
      updateTrace({ conversation_id: conv.id, intent: "auto" });
    }
  } catch (err) {
    ElMessage.error(err.response?.data?.msg || "创建任务失败");
  }
}

function switchConversation(convId) {
  currentConvId.value = convId;
  referenceDrawerVisible.value = false;
  updatePlannerResult(null);
  loadMessages(convId);
  updateTrace({ conversation_id: convId, intent: "auto" });
}

async function handleDeleteConv(conv) {
  try {
    await ElMessageBox.confirm("确定删除这个任务会话及其消息吗？", "删除确认", {
      confirmButtonText: "删除",
      cancelButtonText: "取消",
      type: "warning",
    });
    await deleteAgentConversation(conv.id);
    if (currentConvId.value === conv.id) {
      currentConvId.value = null;
      messages.value = [];
    }
    await loadConversations();
  } catch (err) {
    if (err !== "cancel") console.error(err);
  }
}

function handleConvCommand(command, conv) {
  if (command === "delete") handleDeleteConv(conv);
}

function handleEnter(event) {
  if (!event.shiftKey) sendMessage();
}

function appendLocalAssistantMessage(content) {
  messages.value.push({
    id: `local-${Date.now()}`,
    role: "assistant",
    content,
    created_at: new Date().toISOString(),
  });
  nextTick(scrollToBottom);
}

async function sendMessage() {
  const content = inputMessage.value.trim();
  if (!content || streaming.value) return;

  if (!llmConfigured.value) {
    ElMessage.warning("请先完成模型配置");
    router.push("/home/config");
    return;
  }

  messages.value.push({
    id: `temp-user-${Date.now()}`,
    role: "user",
    content,
    created_at: new Date().toISOString(),
  });
  inputMessage.value = "";
  streaming.value = true;
  streamContent.value = "";
  references.value = [];
  selectedReferenceKey.value = "";
  referenceDrawerVisible.value = false;
  updatePlannerResult(null);
  runPhase.value = "routing";
  let streamCompleted = false;
  let messagesReloaded = false;
  await nextTick();
  scrollToBottom();

  try {
    const response = await fetch(getAgentStreamChatUrl(), {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "text/event-stream",
        ...getAuthHeaders(),
      },
      body: JSON.stringify(buildPayload(content)),
    });

    if (!response.ok || !response.body) {
      throw new Error(`请求失败：${response.status}`);
    }

    runPhase.value = "retrieving";
    const reader = response.body.getReader();
    const decoder = new TextDecoder("utf-8");
    let buffer = "";
    const handlePayload = async (payload) => {
      if (payload.type === "delta") {
        runPhase.value = "generating";
        streamContent.value += payload.content || "";
        await nextTick();
        scrollToBottom();
      } else if (payload.type === "plan") {
        runPhase.value = "routing";
        updateTrace(payload);
      } else if (payload.type === "done") {
        streamCompleted = true;
        if (payload.conversation_id) currentConvId.value = payload.conversation_id;
        updateTrace(payload);
        if (payload.text2sql) applyText2SqlDockState(payload.text2sql);
      } else if (payload.type === "error") {
        throw new Error(payload.content);
      }
    };

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const events = buffer.split("\n\n");
      buffer = events.pop() || "";

      for (const eventText of events) {
        const line = eventText.split("\n").find((item) => item.startsWith("data:"));
        if (!line) continue;
        const payload = JSON.parse(line.slice(5).trim());
        await handlePayload(payload);
      }
    }

    if (buffer.trim()) {
      const line = buffer.split("\n").find((item) => item.startsWith("data:"));
      if (line) {
        await handlePayload(JSON.parse(line.slice(5).trim()));
      }
    }

    if (currentConvId.value) {
      await loadMessages(currentConvId.value);
      messagesReloaded = true;
    }
    try {
      await loadConversations();
    } catch (err) {
      console.warn("刷新智能问答会话列表失败，已忽略", err);
    }
  } catch (err) {
    console.error("智能问答发送失败", err);
    if (streamCompleted || currentConvId.value) {
      try {
        if (currentConvId.value) {
          await loadMessages(currentConvId.value);
          messagesReloaded = true;
        }
        await loadConversations();
      } catch (recoverErr) {
        console.warn("智能问答结果恢复刷新失败", recoverErr);
      }
    }
    if (!streamCompleted && !messagesReloaded) {
      appendLocalAssistantMessage(`这次回答没有生成成功。\n\n原因：${normalizeAgentError(err.message)}`);
    }
  } finally {
    messages.value = messages.value.filter((item) => !String(item.id).startsWith("temp-user-"));
    streaming.value = false;
    streamContent.value = "";
    runPhase.value = "routing";
    await nextTick();
    scrollToBottom();
  }
}

function scrollToBottom() {
  const el = messagesRef.value;
  if (!el) return;
  requestAnimationFrame(() => {
    el.scrollTop = el.scrollHeight;
  });
}

onMounted(async () => {
  await Promise.all([loadConfigStatus(), loadResources(), loadConversations()]);
});

onBeforeUnmount(() => {
  disposeAgentCharts();
});
</script>

<style scoped>
.agent-workbench {
  display: grid;
  grid-template-columns: 220px minmax(620px, 1fr) 300px;
  height: calc(100vh - 106px);
  min-height: 0;
  overflow: hidden;
  border: 1px solid var(--line);
  border-radius: 24px;
  background: #fbfbf8;
  color: var(--text);
}

.agent-rail,
.agent-dock {
  min-width: 0;
  background: #f2f1ec;
}

.agent-rail {
  border-right: 1px solid var(--line);
}

.agent-dock {
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
  min-height: 0;
  height: 100%;
  border-left: 1px solid var(--line);
  padding: 14px;
  overflow-x: hidden;
  overflow-y: auto;
  overscroll-behavior: contain;
  scrollbar-gutter: stable;
}

.rail-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  height: 66px;
  padding: 0 14px;
}

.rail-top span,
.resource-line span,
.trace-item span {
  display: block;
  color: var(--muted);
  font-size: 12px;
}

.rail-top strong {
  display: block;
  margin-top: 2px;
  font-size: 24px;
}

.rail-list {
  height: calc(100% - 66px);
  overflow-y: auto;
  padding: 10px;
}

.rail-item {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 18px;
  gap: 8px;
  align-items: center;
  width: 100%;
  margin-bottom: 6px;
  padding: 12px 14px;
  border: 1px solid transparent;
  border-radius: 14px;
  background: transparent;
  color: var(--text);
  cursor: pointer;
  text-align: left;
}

.rail-item span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.rail-item:hover,
.rail-item.active {
  background: #e6e4dd;
}

.rail-more {
  opacity: 0;
}

.rail-item:hover .rail-more {
  opacity: 1;
}

.agent-stage {
  display: grid;
  grid-template-rows: auto minmax(0, 1fr) auto;
  min-width: 0;
  height: 100%;
  overflow: hidden;
}

.stage-header {
  display: flex;
  justify-content: space-between;
  gap: 18px;
  padding: 22px clamp(28px, 5vw, 64px) 12px;
}

.eyebrow {
  margin: 0 0 8px;
  color: var(--brand);
  font-size: 12px;
  font-weight: 800;
  letter-spacing: 0.16em;
  text-transform: uppercase;
}

.stage-header h1 {
  margin: 0;
  color: var(--text);
  font-size: clamp(24px, 3vw, 34px);
  letter-spacing: -0.04em;
}

.stage-header span {
  display: block;
  margin-top: 8px;
  color: var(--muted);
  font-size: 14px;
}

.status-stack {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 8px;
  flex: 0 0 auto;
  max-width: 300px;
}

.status-stack small {
  max-width: 300px;
  padding: 6px 10px;
  border: 1px solid rgba(16, 163, 127, 0.18);
  border-radius: 999px;
  background: rgba(234, 247, 242, 0.78);
  color: var(--muted);
  font-size: 12px;
  text-align: right;
  line-height: 1.35;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.message-stream {
  display: flex;
  flex-direction: column;
  gap: 18px;
  min-height: 0;
  overflow-y: auto;
  padding: 18px clamp(28px, 5vw, 64px);
  scroll-behavior: smooth;
}

.opening-card {
  width: min(780px, 100%);
  margin: auto;
  padding: 34px;
  border: 1px solid var(--line);
  border-radius: 30px;
  background: #ffffff;
  box-shadow: 0 20px 44px rgba(32, 33, 35, 0.06);
  text-align: center;
}

.opening-mark {
  width: 52px;
  height: 52px;
  display: grid;
  place-items: center;
  margin: 0 auto 16px;
  border-radius: 17px;
  background: var(--brand);
  color: #fff;
  font-size: 26px;
}

.opening-card h2 {
  margin: 0;
  color: var(--text);
  font-size: clamp(28px, 4vw, 42px);
  letter-spacing: -0.04em;
}

.opening-card p {
  max-width: 580px;
  margin: 12px auto 0;
  color: var(--muted);
  line-height: 1.8;
}

.prompt-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
  margin-top: 24px;
}

.prompt-row button {
  min-height: 58px;
  padding: 0 16px;
  border: 1px solid var(--line);
  border-radius: 16px;
  background: #fafaf8;
  color: var(--text);
  cursor: pointer;
  text-align: left;
}

.prompt-row button:hover {
  background: var(--panel-soft);
}

.message-row {
  display: flex;
  gap: 12px;
  width: 100%;
  max-width: 1120px;
}

.message-row.user {
  align-self: flex-end;
  flex-direction: row-reverse;
}

.avatar {
  display: flex;
  flex-shrink: 0;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  border-radius: 999px;
  background: var(--brand);
  color: #fff;
}

.message-row.user .avatar {
  background: #202123;
}

.bubble {
  max-width: 86%;
  padding: 14px 16px;
  border: 1px solid var(--line);
  border-radius: 20px;
  background: #ffffff;
  color: var(--text);
}

.message-row.user .bubble {
  background: #efeee9;
}

.bubble time {
  display: block;
  margin-top: 8px;
  color: var(--muted-2);
  font-size: 11px;
}

.run-steps {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 10px;
}

.run-steps span {
  padding: 4px 9px;
  border-radius: 999px;
  background: #f0efea;
  color: var(--muted);
  font-size: 12px;
}

.run-steps span.active {
  background: var(--app-brand-soft);
  color: var(--brand);
}

.markdown-body {
  font-size: 15px;
  line-height: 1.8;
}

.markdown-body :deep(p) {
  margin: 0 0 8px;
}

.markdown-body :deep(h1),
.markdown-body :deep(h2),
.markdown-body :deep(h3) {
  margin: 14px 0 8px;
  color: var(--text);
  font-size: 18px;
  line-height: 1.35;
}

.markdown-body :deep(code) {
  padding: 2px 5px;
  border-radius: 6px;
  background: #f1f0eb;
  font-family: Consolas, Monaco, monospace;
}

.agent-sql-card {
  display: grid;
  gap: 12px;
  width: min(920px, 100%);
}

.question-bar {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 14px;
  border: 1px solid #cfe8df;
  border-radius: 16px;
  background: linear-gradient(135deg, #eaf7f2, #f7f7f4);
  color: var(--text);
  font-size: 14px;
}

.question-bar .el-icon {
  flex-shrink: 0;
  color: var(--brand);
}

.question-text {
  flex: 1;
  line-height: 1.5;
  word-break: break-word;
}

.section-block {
  overflow: hidden;
  border: 1px solid var(--line);
  border-radius: 16px;
  background: #ffffff;
}

.block-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 14px;
  border-bottom: 1px solid var(--line);
  background: #fbfbf8;
}

.block-title {
  color: var(--muted);
  font-size: 13px;
  font-weight: 800;
}

.sql-pre {
  margin: 0;
  padding: 14px;
  overflow-x: auto;
  background: #f6f6f1;
  color: #174235;
  font-family: Consolas, Monaco, "Courier New", monospace;
  font-size: 13px;
  line-height: 1.65;
  white-space: pre-wrap;
  word-break: break-word;
}

.agent-chart-container {
  width: 100%;
  height: 300px;
  padding: 8px;
  box-sizing: border-box;
}

.summary-body {
  padding: 14px 16px;
  color: var(--text);
  font-size: 14px;
  line-height: 1.85;
}

.summary-body :deep(p) {
  margin: 0 0 8px;
}

.summary-body :deep(.summary-h4) {
  margin: 14px 0 8px;
  padding-left: 10px;
  border-left: 3px solid var(--brand);
  color: var(--brand);
  font-size: 14px;
}

.summary-body :deep(.summary-strong) {
  color: var(--brand);
  font-weight: 700;
}

.analysis-empty {
  padding: 14px 16px;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.8;
}

.table-wrapper {
  overflow-x: auto;
}

.total-count,
.table-tip {
  color: var(--muted);
  font-size: 12px;
}

.table-tip {
  padding: 10px 14px;
  border-top: 1px solid var(--line);
  background: #fbfbf8;
}

.agent-sql-card :deep(.el-table) {
  background: #ffffff !important;
  --el-table-bg-color: #ffffff;
  --el-table-tr-bg-color: #ffffff;
  --el-table-header-bg-color: #f5f4ef;
  --el-table-row-hover-bg-color: #f8f7f2;
  --el-table-border-color: #e9e6dd;
  --el-table-text-color: #33363b;
  --el-table-header-text-color: #6b6f76;
}

.agent-sql-card :deep(.el-table th.el-table__cell) {
  background: #f5f4ef !important;
  color: var(--muted) !important;
  border-bottom-color: var(--line) !important;
}

.agent-sql-card :deep(.el-table td.el-table__cell) {
  color: var(--text) !important;
  border-bottom-color: var(--line) !important;
}

.agent-sql-card :deep(.el-table__body tr:hover > td) {
  background: #f8f7f2 !important;
}

.composer {
  flex-shrink: 0;
  padding: 12px clamp(28px, 5vw, 64px) 18px;
  background: linear-gradient(180deg, rgba(251, 251, 248, 0), #fbfbf8 24%);
}

.composer-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 112px;
  gap: 10px;
  width: min(1120px, 100%);
  max-width: none;
  margin: 0 auto;
  padding: 8px;
  border: 1px solid var(--line-strong);
  border-radius: 22px;
  background: #fff;
  box-shadow: 0 14px 34px rgba(32, 33, 35, 0.08);
}

.composer-row :deep(.el-textarea__inner) {
  min-height: 54px !important;
  border: none !important;
  border-radius: 14px !important;
  background: transparent !important;
  box-shadow: none !important;
}

.composer-row .el-button {
  height: 54px;
  border-radius: 16px;
}

.dock-card {
  min-height: 0;
  flex: 0 0 auto;
  padding: 14px;
  border: 1px solid var(--line);
  border-radius: 18px;
  background: #ffffff;
  overflow: visible;
}

.dock-title {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 12px;
  color: var(--text);
  font-size: 13px;
  font-weight: 800;
}

.dock-title-main {
  display: inline-flex;
  min-width: 0;
  align-items: center;
  gap: 8px;
}

.reference-actions {
  display: inline-flex;
  flex-shrink: 0;
  align-items: center;
  gap: 7px;
  color: var(--muted);
  font-size: 12px;
  font-weight: 500;
}

.reference-actions button {
  border: 0;
  background: transparent;
  color: var(--brand);
  cursor: pointer;
  font-size: 12px;
}

.reference-actions button:hover {
  text-decoration: underline;
}

.mode-pill {
  padding: 14px;
  border-radius: 16px;
  background: var(--app-brand-soft);
}

.mode-pill strong,
.mode-pill span,
.resource-line strong,
.resource-line span {
  display: block;
}

.mode-pill strong {
  margin-bottom: 6px;
  color: var(--text);
}

.mode-pill span,
.dock-note {
  color: var(--muted);
  font-size: 12px;
  line-height: 1.6;
}

.resource-line {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 0;
  border-bottom: 1px solid var(--line);
}

.resource-line strong {
  color: var(--text);
  font-size: 13px;
}

.dock-note {
  margin: 12px 0 0;
}

.planner-result {
  display: grid;
  gap: 8px;
  margin-bottom: 10px;
  padding: 12px;
  border: 1px solid rgba(16, 163, 127, 0.18);
  border-radius: 16px;
  background: linear-gradient(135deg, #eefaf6, #fbfbf8);
}

.planner-eyebrow {
  color: var(--brand);
  font-size: 12px;
  font-weight: 800;
  letter-spacing: 0.08em;
}

.planner-result strong {
  color: var(--text);
  font-size: 13px;
  line-height: 1.45;
}

.planner-tools {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.planner-tools span {
  padding: 4px 8px;
  border-radius: 999px;
  background: #ffffff;
  color: #0f765f;
  font-size: 12px;
  box-shadow: inset 0 0 0 1px rgba(16, 163, 127, 0.12);
}

.trace-list,
.reference-list {
  display: grid;
  gap: 8px;
  min-width: 0;
}

.trace-list {
  max-height: 240px;
  overflow-x: hidden;
  overflow-y: auto;
  padding-right: 2px;
}

.references-card {
  display: flex;
  flex-direction: column;
  min-width: 0;
  flex: 0 0 auto;
  height: clamp(360px, 56vh, 680px);
  min-height: 360px;
  max-height: 680px;
  overflow: hidden;
}

.references-card .dock-title {
  flex: 0 0 auto;
  justify-content: space-between;
}

.references-card .reference-list {
  flex: 1 1 0;
  min-height: 0;
  height: 100%;
  overflow-x: hidden;
  overflow-y: scroll;
  overscroll-behavior: contain;
  padding-right: 8px;
  scrollbar-gutter: stable;
}

.references-card .reference-list::-webkit-scrollbar,
.trace-list::-webkit-scrollbar {
  width: 8px;
}

.references-card .reference-list::-webkit-scrollbar-thumb,
.trace-list::-webkit-scrollbar-thumb {
  border-radius: 999px;
  background: #c8c3b8;
}

.references-card .reference-list::-webkit-scrollbar-track,
.trace-list::-webkit-scrollbar-track {
  background: #f3f1eb;
  border-radius: 999px;
}

.trace-item,
.reference-item {
  min-width: 0;
  max-width: 100%;
  padding: 12px;
  border: 1px solid var(--line);
  border-radius: 14px;
  background: var(--panel-soft);
  overflow: hidden;
  cursor: pointer;
  transition: border-color 0.18s ease, background 0.18s ease, box-shadow 0.18s ease;
}

.reference-item:hover {
  border-color: rgba(16, 163, 127, 0.24);
  background: #ffffff;
  box-shadow: 0 8px 20px rgba(32, 33, 35, 0.05);
}

.trace-item strong,
.reference-item strong,
.reference-item span {
  display: block;
}

.trace-item strong,
.reference-item strong {
  margin-top: 5px;
  color: var(--text);
  font-size: 13px;
  line-height: 1.45;
  overflow-wrap: anywhere;
  word-break: break-word;
}

.reference-item span,
.reference-item p {
  color: var(--muted);
  font-size: 12px;
  line-height: 1.55;
  overflow-wrap: anywhere;
  word-break: break-word;
  white-space: normal;
}

.dock-source-tables {
  display: grid;
  gap: 10px;
  min-width: 0;
  margin-top: 10px;
}

.dock-source-tables.compact {
  gap: 8px;
}

.dock-source-table {
  min-width: 0;
  padding: 10px;
  border: 1px solid #e3ebe6;
  border-radius: 14px;
  background: #fbfdfb;
  overflow: hidden;
}

.dock-source-table strong {
  margin-top: 0;
}

.dock-source-table p {
  margin: 6px 0 8px;
}

.dock-source-columns {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.dock-source-columns span {
  display: inline-flex;
  padding: 4px 7px;
  border-radius: 999px;
  background: #edf7f3;
  color: #0f765f;
  font-size: 11px;
}

:deep(.reference-drawer .el-drawer__body) {
  padding-top: 4px;
}

.reference-detail-shell {
  display: grid;
  grid-template-columns: 220px minmax(0, 1fr);
  gap: 18px;
  min-height: 0;
  height: 100%;
}

.reference-detail-list {
  display: grid;
  gap: 8px;
  min-height: 0;
  overflow-y: auto;
  padding-right: 4px;
}

.reference-detail-tab {
  display: grid;
  gap: 4px;
  padding: 12px;
  border: 1px solid var(--line);
  border-radius: 14px;
  background: #fafaf8;
  color: var(--text);
  cursor: pointer;
  text-align: left;
}

.reference-detail-tab strong {
  font-size: 13px;
  line-height: 1.45;
}

.reference-detail-tab span {
  color: var(--muted);
  font-size: 12px;
  line-height: 1.5;
}

.reference-detail-tab.active {
  border-color: rgba(16, 163, 127, 0.32);
  background: #f4fbf8;
}

.reference-detail-main {
  display: grid;
  gap: 14px;
  min-width: 0;
  min-height: 0;
  overflow-y: auto;
  padding-right: 6px;
}

.reference-detail-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.reference-detail-eyebrow {
  display: inline-block;
  margin-bottom: 6px;
  color: var(--brand);
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.reference-detail-header h3 {
  margin: 0;
  font-size: 18px;
  line-height: 1.35;
}

.reference-detail-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.reference-detail-meta span {
  padding: 5px 8px;
  border-radius: 999px;
  background: #edf7f3;
  color: #0f765f;
  font-size: 12px;
}

.reference-score-tip {
  margin: -4px 0 0;
  color: var(--muted);
  font-size: 12px;
  line-height: 1.6;
}

.reference-detail-content {
  padding: 14px 16px;
  border: 1px solid var(--line);
  border-radius: 16px;
  background: #fffdf8;
  color: #4a4842;
  font-size: 14px;
  line-height: 1.9;
  white-space: pre-wrap;
}

.reference-detail-tables {
  display: grid;
  gap: 10px;
}

@media (max-width: 900px) {
  .reference-detail-shell {
    grid-template-columns: 1fr;
  }

  .reference-detail-list {
    max-height: 180px;
    padding-right: 0;
  }
}

.feedback-button {
  width: 100%;
  margin-top: 12px;
}

.cursor {
  display: inline-block;
  width: 7px;
  height: 16px;
  margin-left: 3px;
  background: var(--brand);
  animation: blink 1s infinite;
}

@keyframes blink {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.18; }
}

@media (max-width: 1280px) {
  .agent-workbench {
    grid-template-columns: 210px minmax(0, 1fr);
  }

  .agent-dock {
    display: none;
  }
}

@media (max-height: 780px) and (min-width: 1281px) {
  .agent-dock {
    overflow-y: auto;
  }
}

@media (max-width: 820px) {
  .agent-workbench {
    grid-template-columns: 1fr;
    height: calc(100vh - 88px);
  }

  .agent-rail {
    display: none;
  }

  .stage-header {
    flex-direction: column;
  }

  .status-stack {
    justify-items: start;
  }

  .prompt-row,
  .composer-row {
    grid-template-columns: 1fr;
  }

  .message-row,
  .bubble {
    max-width: 100%;
  }
}
</style>

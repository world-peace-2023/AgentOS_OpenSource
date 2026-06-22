<template>
  <div class="text2sql-chat-page">
    <div class="chat-sidebar">
      <div class="sidebar-header">
        <div>
          <h3>智能问数</h3>
          <p class="sidebar-desc">智能查询助手</p>
        </div>
        <el-button type="primary" @click="gotoConfig">管理数据源</el-button>
      </div>

      <div class="sidebar-section">
        <div class="section-title">数据源</div>
        <el-select
          v-model="selectedDsId"
          placeholder="请选择数据源"
          filterable
          clearable
          style="width: 100%;"
        >
          <el-option
            v-for="ds in dataSourceList"
            :key="ds.id"
            :label="`${ds.name} (${ds.db_type})`"
            :value="ds.id"
          />
        </el-select>
        <div v-if="dataSourceList.length === 0" class="empty-note">
          当前无可用数据源，请前往"模型配置"页添加。
        </div>
      </div>

      <div class="sidebar-section history-panel">
        <div class="section-title">历史记录</div>
        <div v-if="historyList.length === 0" class="empty-note">暂无查询记录</div>
        <div v-else class="history-list" v-loading="historyLoading">
          <div
            v-for="item in historyList"
            :key="item.id"
            class="history-item"
            :class="{ active: currentResult && currentResult.historyId === item.id }"
            @click="selectHistory(item)"
          >
            <div class="history-row">
              <div class="history-question">{{ item.natural_language || item.generated_sql?.slice(0, 30) || '未命名查询' }}</div>
              <el-button
                link
                size="small"
                type="danger"
                :icon="Delete"
                class="history-delete-btn"
                @click.stop="handleDeleteHistory(item)"
              />
            </div>
            <div class="history-meta">
              <el-tag :type="item.status === 'success' ? 'success' : 'danger'" size="mini" effect="dark">
                {{ item.status === 'success' ? '成功' : '失败' }}
              </el-tag>
              <span>{{ formatDate(item.created_at) }}</span>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div class="chat-main">
      <div class="chat-main-header">
        <div class="header-left">
          <h4>智能问数</h4>
          <p>选择左侧数据源，输入自然语言问题，系统会生成安全 SQL 并展示结果。</p>
        </div>
        <el-button type="primary" :icon="Plus" @click="newQuery" class="new-query-btn">
          新增查询
        </el-button>
      </div>

      <!-- 结果展示区 -->
      <div class="result-area" v-if="selectedDsId" ref="resultAreaRef">
        <!-- 当前问题栏 -->
        <div v-if="currentResult" class="question-bar">
          <el-icon><UserFilled /></el-icon>
          <span class="question-text">{{ currentResult.question }}</span>
        </div>

        <!-- 加载中 -->
        <div v-if="querying" class="loading-block">
          <el-icon class="is-loading" :size="24"><Loading /></el-icon>
          <span>正在生成 SQL 并执行查询...</span>
        </div>

        <!-- 结果内容 -->
        <div v-if="currentResult && !querying" class="result-content">
          <!-- SQL 展示 -->
          <div v-if="currentResult.sql" class="section-block sql-block">
            <div class="block-header">
              <span class="block-title">生成 SQL</span>
              <el-button type="primary" link size="small" :icon="CopyDocument" @click="copySql(currentResult.sql)">
                复制
              </el-button>
            </div>
            <pre class="sql-pre">{{ currentResult.sql }}</pre>
          </div>

          <div v-if="currentResult.selectionTrace && currentResult.selectionTrace.candidate_tables?.length" class="section-block trace-block">
            <div class="block-header">
              <span class="block-title">表/字段选择依据</span>
            </div>
            <div class="trace-grid">
              <div v-for="table in currentResult.selectionTrace.candidate_tables" :key="table.table_name" class="trace-card">
                <div class="trace-card-title">
                  <strong>{{ table.table_name }}</strong>
                  <span v-if="table.table_comment">{{ table.table_comment }}</span>
                </div>
                <div class="trace-card-body">
                  <span class="trace-badge">表分 {{ table.table_score }}</span>
                  <div class="trace-columns" v-if="table.columns?.length">
                    <span v-for="col in table.columns.slice(0, 5)" :key="col.name" class="trace-chip">
                      {{ col.name }} <em v-if="col.comment">· {{ col.comment }}</em>
                    </span>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- 图表展示 -->
          <div v-if="currentResult.result && currentResult.result.length > 0 && chartDataValid" class="section-block chart-block">
            <div class="block-header">
              <span class="block-title">图表展示</span>
              <el-select v-model="currentResult.chartType" size="small" style="width: 100px" @change="renderCharts">
                <el-option label="自动" value="auto" />
                <el-option label="饼图" value="pie" />
                <el-option label="柱状图" value="bar" />
                <el-option label="折线图" value="line" />
              </el-select>
            </div>
            <div id="chart-main" class="chart-container"></div>
          </div>

          <!-- 分页表格 -->
          <div v-if="currentResult.result && currentResult.result.length > 0" class="section-block table-block">
            <div class="block-header">
              <span class="block-title">查询结果</span>
              <div class="table-controls">
                <span class="total-count">共 {{ currentResult.result.length }} 条</span>
                <el-select
                  v-model="currentResult.pageSize"
                  size="small"
                  style="width: 90px"
                  @change="handlePageSizeChange"
                >
                  <el-option label="10条/页" :value="10" />
                  <el-option label="20条/页" :value="20" />
                  <el-option label="30条/页" :value="30" />
                  <el-option label="50条/页" :value="50" />
                </el-select>
              </div>
            </div>
            <div class="table-wrapper">
              <el-table :data="getPagedData()" size="small" style="width: 100%" border>
                <el-table-column
                  v-for="key in getResultColumns()"
                  :key="key"
                  :prop="key"
                  :label="key"
                  min-width="120"
                  show-overflow-tooltip
                />
              </el-table>
            </div>
            <el-pagination
              v-if="currentResult.result.length > (currentResult.pageSize || 10)"
              small
              layout="prev, pager, next"
              :total="currentResult.result.length"
              :page-size="currentResult.pageSize || 10"
              :current-page="currentResult.currentPage || 1"
              @current-change="handlePageChange"
              class="result-pagination"
            />
          </div>

          <!-- AI 总结分析：查询结果先展示，用户需要时再生成 -->
          <div v-if="currentResult.result && currentResult.result.length > 0" class="section-block summary-block">
            <div class="block-header">
              <span class="block-title">内容分析</span>
              <el-button
                v-if="!currentResult.summary"
                type="primary"
                size="small"
                :loading="analyzing"
                :disabled="!currentResult.historyId"
                @click="handleAnalyze"
              >
                生成数据分析
              </el-button>
            </div>
            <div v-if="currentResult.summary" class="summary-body" v-html="renderSummary(currentResult.summary)"></div>
            <div v-else class="analysis-empty">
              已先返回数据库查询结果。如需趋势、异常和建议，可点击右侧按钮生成分析。
            </div>
          </div>

          <!-- 错误信息 -->
          <div v-if="currentResult.isError" class="section-block error-block">
            <div class="error-body">{{ currentResult.content }}</div>
          </div>
        </div>

        <!-- 空状态 -->
        <div v-if="!currentResult && !querying" class="result-empty">
          <el-empty description="输入问题开始查询" :image-size="80" />
        </div>
      </div>

      <div v-else class="main-empty">
        <el-empty description="请先选择一个数据源，然后输入问题开始查询" :image-size="80">
          <el-button type="primary" @click="gotoConfig">前往模型配置</el-button>
        </el-empty>
      </div>

      <div class="input-area">
        <el-input
          v-model="queryInput"
          type="textarea"
          :rows="3"
          placeholder="输入您的问题，例如：查询最近7天注册用户数量"
          resize="none"
          :disabled="!selectedDsId || querying"
          @keydown.enter.prevent="handleEnter"
        />
        <el-button
          type="primary"
          :icon="Search"
          :loading="querying"
          :disabled="!selectedDsId || !queryInput.trim()"
          class="send-btn"
          @click="handleQuery"
        >
          发送
        </el-button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, nextTick, computed } from "vue";
import { useRouter } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";
import { Search, UserFilled, Cpu, CopyDocument, Plus, Loading, Delete } from "@element-plus/icons-vue";
import { analyzeQuery, getDataSourceList, text2sqlQuery, getQueryHistory, deleteQueryHistory } from "../../api/text2sql";
import { checkConfigStatus } from "../../api/config";
import * as echarts from "echarts";

const router = useRouter();
const dataSourceList = ref([]);
const selectedDsId = ref(null);
const queryInput = ref("");
const currentResult = ref(null);
const querying = ref(false);
const analyzing = ref(false);
const historyList = ref([]);
const historyLoading = ref(false);
const resultAreaRef = ref(null);

// 图表实例
let chartInstance = null;

const chartDataValid = computed(() => {
  if (!currentResult.value || !currentResult.value.rawResult) return false;
  const raw = currentResult.value.rawResult;
  if (!raw.columns || !raw.rows || raw.rows.length === 0) return false;
  return hasNumericAndCategory(raw);
});

const selectionTrace = computed(() => currentResult.value?.selectionTrace || null);

function formatDate(dateStr) {
  if (!dateStr) return "—";
  const d = new Date(dateStr);
  return d.toLocaleString("zh-CN", {
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function getResultColumns() {
  return currentResult.value?.result?.length > 0 ? Object.keys(currentResult.value.result[0]) : [];
}

function getPagedData() {
  if (!currentResult.value || !currentResult.value.result) return [];
  const size = currentResult.value.pageSize || 10;
  const page = currentResult.value.currentPage || 1;
  const start = (page - 1) * size;
  return currentResult.value.result.slice(start, start + size);
}

function handlePageChange(page) {
  if (currentResult.value) currentResult.value.currentPage = page;
}

function handlePageSizeChange() {
  if (currentResult.value) currentResult.value.currentPage = 1;
}

function scrollToTop() {
  nextTick(() => {
    const el = resultAreaRef.value;
    if (el) el.scrollTop = 0;
  });
}

function formatQueryResult(rawResult) {
  if (!rawResult || typeof rawResult !== "object") return [];
  if (Array.isArray(rawResult)) return rawResult;
  const cols = rawResult.columns || [];
  const rows = rawResult.rows || [];
  return rows.map((row) => {
    const obj = {};
    cols.forEach((col, idx) => {
      obj[col] = row[idx];
    });
    return obj;
  });
}

function hasNumericAndCategory(rawResult) {
  if (!rawResult || !rawResult.columns || !rawResult.rows || rawResult.rows.length === 0) return false;
  const cols = rawResult.columns;
  const rows = rawResult.rows;
  const numericIndices = [];
  cols.forEach((_, idx) => {
    const isNum = rows.every(
      (row) =>
        row[idx] === null ||
        row[idx] === undefined ||
        typeof row[idx] === "number" ||
        !isNaN(Number(row[idx]))
    );
    if (isNum) numericIndices.push(idx);
  });
  const categoryIndices = cols.map((_, idx) => idx).filter((idx) => !numericIndices.includes(idx));
  return numericIndices.length > 0 && categoryIndices.length > 0;
}

function extractChartData(rawResult) {
  const cols = rawResult.columns;
  const rows = rawResult.rows;

  const excludedCategoryKeys = ["id", "create_by", "update_by", "create_time", "update_time", "sys_org_code"];
  const preferredCategoryKeys = ["good_name", "goods_name", "product_name", "item_name", "sku_name", "name", "title"];
  const preferredValueKeys = ["num", "quantity", "qty", "count", "zong_price", "total_price", "amount", "price"];
  const numericIndices = [];
  cols.forEach((_, idx) => {
    const isNum = rows.every(
      (row) =>
        row[idx] === null ||
        row[idx] === undefined ||
        typeof row[idx] === "number" ||
        !isNaN(Number(row[idx]))
    );
    if (isNum) numericIndices.push(idx);
  });

  const categoryIndices = cols
    .map((_, idx) => idx)
    .filter((idx) => !numericIndices.includes(idx) && !excludedCategoryKeys.includes(String(cols[idx]).toLowerCase()));

  if (numericIndices.length === 0 || categoryIndices.length === 0) return null;

  const categoryIdx =
    preferredCategoryKeys.map((key) => cols.findIndex((col) => String(col).toLowerCase() === key)).find((idx) => idx >= 0) ??
    categoryIndices[0];
  const valueIdx =
    preferredValueKeys.map((key) => cols.findIndex((col) => String(col).toLowerCase() === key)).find((idx) => idx >= 0) ??
    numericIndices.find((idx) => !String(cols[idx]).toLowerCase().endsWith("id")) ??
    numericIndices[0];

  return {
    names: rows.map((row) => String(row[categoryIdx] ?? "未知")),
    values: rows.map((row) => Number(row[valueIdx]) || 0),
    categoryName: cols[categoryIdx],
    valueName: cols[valueIdx],
  };
}

function buildChartOption(rawResult, chartType = "auto") {
  if (!rawResult || !rawResult.columns || !rawResult.rows || rawResult.rows.length === 0) {
    return null;
  }

  const data = extractChartData(rawResult);
  if (!data) return null;

  const pieData = data.names.map((name, i) => ({ name, value: data.values[i] }));

  // auto 模式默认用柱状图，业务明细数据比饼图更稳定、可读。
  const effectiveType = chartType === "auto" ? "bar" : chartType;

  const tooltipFmt = (params) => {
    if (Array.isArray(params)) {
      const p = params[0];
      return `${p.name}<br/><span style="display:inline-block;margin-right:4px;border-radius:50%;width:10px;height:10px;background:${p.color};"></span>${data.valueName}: <strong>${p.value}</strong>`;
    }
    return `${params.name}<br/><span style="display:inline-block;margin-right:4px;border-radius:50%;width:10px;height:10px;background:${params.color};"></span>${data.valueName}: <strong>${params.value}</strong>`;
  };

  if (effectiveType === "pie") {
    return {
      tooltip: { trigger: "item", formatter: tooltipFmt },
      series: [
        {
          name: data.valueName,
          type: "pie",
          radius: "50%",
          data: pieData,
          emphasis: {
            itemStyle: {
              shadowBlur: 10,
              shadowOffsetX: 0,
              shadowColor: "rgba(0, 0, 0, 0.5)",
            },
          },
        },
      ],
    };
  }

  if (effectiveType === "line") {
    return {
      tooltip: { trigger: "axis", formatter: tooltipFmt },
      grid: { left: "3%", right: "4%", bottom: "3%", containLabel: true },
      xAxis: {
        type: "category",
        data: data.names,
        axisLabel: { interval: 0, rotate: data.names.length > 8 ? 30 : 0 },
      },
      yAxis: { type: "value", name: data.valueName },
      series: [
        {
          name: data.valueName,
          data: data.values,
          type: "line",
          smooth: true,
          itemStyle: { color: "#409eff" },
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: "rgba(64,158,255,0.3)" },
              { offset: 1, color: "rgba(64,158,255,0.05)" },
            ]),
          },
        },
      ],
    };
  }

  // bar (default)
  return {
    tooltip: { trigger: "axis", formatter: tooltipFmt },
    grid: { left: "3%", right: "4%", bottom: "3%", containLabel: true },
    xAxis: {
      type: "category",
      data: data.names,
      axisLabel: { interval: 0, rotate: data.names.length > 8 ? 30 : 0 },
    },
    yAxis: { type: "value", name: data.valueName },
    series: [
      {
        name: data.valueName,
        data: data.values,
        type: "bar",
        itemStyle: { borderRadius: [4, 4, 0, 0], color: "#10b981" },
      },
    ],
  };
}

async function renderCharts() {
  await nextTick();
  requestAnimationFrame(() => {
    if (!currentResult.value || !chartDataValid.value) {
      if (chartInstance) {
        chartInstance.dispose();
        chartInstance = null;
      }
      return;
    }

    const dom = document.getElementById("chart-main");
    if (!dom) {
      setTimeout(() => {
        const retryDom = document.getElementById("chart-main");
        if (retryDom && currentResult.value) renderCharts();
      }, 80);
      return;
    }

    const rawResult = currentResult.value.rawResult;
    const chartType = currentResult.value.chartType || "auto";
    const option = buildChartOption(rawResult, chartType);
    if (!option) {
      if (chartInstance) {
        chartInstance.dispose();
        chartInstance = null;
      }
      return;
    }

    if (chartInstance) {
      chartInstance.dispose();
      chartInstance = null;
    }
    chartInstance = echarts.init(dom);
    chartInstance.setOption(option);
    setTimeout(() => chartInstance?.resize(), 80);
  });
}

function copySql(sql) {
  if (!sql) return;
  navigator.clipboard
    .writeText(sql)
    .then(() => ElMessage.success("SQL 已复制到剪贴板"))
    .catch(() => ElMessage.error("复制失败"));
}

function newQuery() {
  currentResult.value = null;
  queryInput.value = "";
  if (chartInstance) {
    chartInstance.dispose();
    chartInstance = null;
  }
}

function renderSummary(summary) {
  if (!summary) return "";
  return summary
    .replace(/^### (.+)$/gm, '<h4 class="summary-h4">$1</h4>')
    .replace(/\*\*(.+?)\*\*/g, '<strong class="summary-strong">$1</strong>')
    .replace(/^- (.+)$/gm, '<li class="summary-li">$1</li>')
    .replace(/\n/g, '<br>');
}

async function loadDataSources() {
  try {
    const res = await getDataSourceList();
    dataSourceList.value = res.data?.data || [];
    if (!selectedDsId.value && dataSourceList.value.length > 0) {
      selectedDsId.value = dataSourceList.value[0].id;
    }
  } catch (err) {
    console.error("加载数据源失败", err);
  }
}

async function loadHistory() {
  historyLoading.value = true;
  try {
    const res = await getQueryHistory({ page: 1, page_size: 20 });
    const data = res.data?.data || {};
    historyList.value = data.items || [];
  } catch (err) {
    console.error("加载历史失败", err);
  } finally {
    historyLoading.value = false;
  }
}

function gotoConfig() {
  router.push("/home/config");
}

function handleEnter(event) {
  if (!event.shiftKey) handleQuery();
}

async function handleDeleteHistory(item) {
  try {
    await ElMessageBox.confirm('确定删除这条查询记录吗？', '提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning',
    });
    await deleteQueryHistory(item.id);
    ElMessage.success('删除成功');
    // 如果删除的是当前展示的记录，清空右侧结果
    if (currentResult.value && currentResult.value.historyId === item.id) {
      currentResult.value = null;
      if (chartInstance) {
        chartInstance.dispose();
        chartInstance = null;
      }
    }
    await loadHistory();
  } catch (err) {
    if (err !== 'cancel') {
      console.error('删除失败', err);
      ElMessage.error('删除失败');
    }
  }
}

function selectHistory(item) {
  const rawResult = item.result || {};
  currentResult.value = {
    historyId: item.id,
    question: item.natural_language,
    sql: item.generated_sql || item.executed_sql,
    summary: item.summary || "",
    result: formatQueryResult(rawResult),
    rawResult: rawResult,
    chartType: "auto",
    currentPage: 1,
    pageSize: 10,
    created_at: item.created_at,
  };
  scrollToTop();
  renderCharts();
}

function normalizeText2SqlError(err) {
  const raw = err?.response?.data?.msg || err?.response?.data?.detail || err?.message || "查询失败";
  const message = String(raw);
  if (/timeout|timed out|exceeded|ECONNABORTED/i.test(message)) {
    return "查询执行时间较长，已超过当前等待时间。请稍后重试；如果使用本地 Ollama，建议换用更快模型或提高模型配置里的超时时间。";
  }
  if (/connect|connection|refused|operationalerror|psycopg|pymysql|database/i.test(message)) {
    return "数据源暂时无法连接，请先在数据源配置中测试连接。";
  }
  if (/llm|model|api|ollama/i.test(message)) {
    return "模型调用失败，请检查当前启用的模型配置是否可用。";
  }
  return message || "查询失败";
}

async function handleAnalyze() {
  if (!currentResult.value?.historyId || analyzing.value) return;
  analyzing.value = true;
  try {
    const res = await analyzeQuery(currentResult.value.historyId);
    const summary = res.data?.data?.summary || "";
    currentResult.value.summary = summary;
    ElMessage.success("数据分析已生成");
    await loadHistory();
  } catch (err) {
    console.error("生成分析失败", err);
    ElMessage.error(normalizeText2SqlError(err));
  } finally {
    analyzing.value = false;
  }
}

async function handleQuery() {
  if (!selectedDsId.value || !queryInput.value.trim()) return;

  try {
    const res = await checkConfigStatus();
    const status = res.data?.data || res.data;
    if (!status?.llm?.configured) {
      ElMessageBox.alert(
        "当前尚未配置大语言模型，无法使用智能问数功能。请先完成模型配置。",
        "模型配置缺失",
        {
          confirmButtonText: "前往配置",
          type: "warning",
          callback: (action) => {
            if (action === "confirm") router.push("/home/config");
          },
        }
      );
      return;
    }
  } catch (err) {
    console.error("配置检查失败", err);
  }

  const question = queryInput.value.trim();
  queryInput.value = "";

  // 清除旧图表
  if (chartInstance) {
    chartInstance.dispose();
    chartInstance = null;
  }

  querying.value = true;
  currentResult.value = {
    historyId: null,
    question,
    sql: "",
    summary: "",
    result: [],
    rawResult: null,
    selectionTrace: null,
    chartType: "auto",
    currentPage: 1,
    pageSize: 10,
    created_at: new Date().toISOString(),
  };
  scrollToTop();

  try {
    const res = await text2sqlQuery(selectedDsId.value, question);
    const result = res.data?.data || {};
    const rawResult = result.result;

    currentResult.value = {
      historyId: result.query_id || null,
      question,
      sql: result.sql,
      summary: result.summary || "",
      result: formatQueryResult(rawResult),
      rawResult: rawResult,
      selectionTrace: result.selection_trace || null,
      chartType: "auto",
      currentPage: 1,
      pageSize: 10,
      created_at: new Date().toISOString(),
    };
    scrollToTop();
    querying.value = false;
    await nextTick();
    renderCharts();
    await loadHistory();
  } catch (err) {
    console.error("查询失败", err);
    const errorMsg = normalizeText2SqlError(err);
    ElMessage.error(errorMsg);
    currentResult.value = {
      historyId: null,
      question,
      sql: "",
      summary: "",
      result: [],
      rawResult: null,
      selectionTrace: null,
      chartType: "auto",
      currentPage: 1,
      pageSize: 10,
      isError: true,
      content: `查询出错：${errorMsg}`,
      created_at: new Date().toISOString(),
    };
  } finally {
    querying.value = false;
  }
}

onMounted(() => {
  loadDataSources();
  loadHistory();
});
</script>

<style scoped>
.text2sql-chat-page {
  display: flex;
  gap: 18px;
  min-height: calc(100vh - 40px);
  box-sizing: border-box;
}

/* 侧边栏 */
.chat-sidebar {
  width: 260px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  flex-shrink: 0;
}

.sidebar-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 0 4px;
}

.sidebar-header h3 {
  margin: 0;
  font-size: 18px;
  color: #fff;
}

.sidebar-desc {
  margin: 4px 0 0;
  color: rgba(255, 255, 255, 0.55);
  font-size: 12px;
}

.sidebar-section {
  background: rgba(255, 255, 255, 0.03);
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 14px;
  padding: 10px;
}

.section-title {
  font-size: 14px;
  font-weight: 600;
  color: #fff;
  margin-bottom: 12px;
}

.empty-note {
  margin-top: 12px;
  color: rgba(255, 255, 255, 0.45);
  font-size: 13px;
}

.history-panel {
  flex: 1;
  overflow: hidden;
}

.history-list {
  max-height: calc(100vh - 320px);
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.history-item {
  padding: 3px 7px;
  border-radius: 10px;
  background: rgba(255, 255, 255, 0.02);
  border: 1px solid rgba(255, 255, 255, 0.06);
  cursor: pointer;
  transition: background 0.2s ease, border-color 0.2s ease;
  min-height: 60px;
}

.history-item:hover {
  background: rgba(255, 255, 255, 0.05);
  border-color: rgba(255, 255, 255, 0.12);
}

.history-item:hover .history-delete-btn {
  opacity: 1;
}

.history-item.active {
  background: rgba(64, 158, 255, 0.12);
  border-color: rgba(64, 158, 255, 0.4);
}

.history-row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 8px;
}

.history-question {
  color: rgba(255, 255, 255, 0.85);
  font-size: 13px;
  line-height: 1.4;
  flex: 1;
  min-width: 0;
  word-break: break-word;
}

.history-delete-btn {
  opacity: 0;
  transition: opacity 0.2s ease;
  padding: 2px !important;
  height: auto !important;
  flex-shrink: 0;
}

.history-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  color: rgba(255, 255, 255, 0.45);
}

/* 主聊天区 */
.chat-main {
  flex: 1;
  display: flex;
  flex-direction: column;
  background: rgba(255, 255, 255, 0.015);
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 16px;
  overflow: hidden;
  min-width: 0;
}

.chat-main-header {
  padding: 18px 24px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
  flex-shrink: 0;
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
}

.header-left {
  flex: 1;
  min-width: 0;
}

.chat-main-header h4 {
  margin: 0;
  color: #fff;
  font-size: 16px;
}

.chat-main-header p {
  margin: 6px 0 0;
  color: rgba(255, 255, 255, 0.5);
  font-size: 13px;
}

.new-query-btn {
  flex-shrink: 0;
  height: 36px;
}

/* 结果区域 */
.result-area {
  flex: 1;
  padding: 20px 24px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.result-empty {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
}

.main-empty {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 0 20px;
}

/* 问题栏 */
.question-bar {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 16px;
  background: linear-gradient(135deg, rgba(114, 46, 209, 0.15), rgba(64, 158, 255, 0.15));
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 12px;
  color: rgba(255, 255, 255, 0.95);
  font-size: 14px;
}

.question-bar .el-icon {
  color: #409eff;
  flex-shrink: 0;
}

.question-text {
  line-height: 1.5;
}

/* 加载中 */
.loading-block {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  padding: 40px;
  color: rgba(255, 255, 255, 0.6);
  font-size: 14px;
}

.loading-block .is-loading {
  animation: rotating 2s linear infinite;
  color: #409eff;
}

@keyframes rotating {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}

/* 结果内容 */
.result-content {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.section-block {
  background: rgba(0, 0, 0, 0.18);
  border: 1px solid rgba(255, 255, 255, 0.06);
  border-radius: 12px;
  overflow: hidden;
}

.block-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 14px;
  background: rgba(255, 255, 255, 0.03);
  border-bottom: 1px solid rgba(255, 255, 255, 0.06);
}

.block-title {
  font-size: 13px;
  font-weight: 600;
  color: rgba(255, 255, 255, 0.75);
}

/* SQL 区域 */
.sql-pre {
  padding: 12px 14px;
  margin: 0;
  font-family: Consolas, Monaco, "Courier New", monospace;
  font-size: 13px;
  color: #a5d6ff;
  overflow-x: auto;
  white-space: pre-wrap;
  word-break: break-word;
  line-height: 1.6;
}

/* 总结区域 */
.summary-body {
  padding: 14px 16px;
  font-size: 13px;
  line-height: 1.9;
  color: rgba(255, 255, 255, 0.88);
}

.analysis-empty {
  padding: 14px 16px;
  color: var(--app-text-muted);
  font-size: 13px;
  line-height: 1.8;
}

.summary-body .summary-h4 {
  margin: 16px 0 8px;
  font-size: 14px;
  font-weight: 600;
  color: #409eff;
  border-left: 3px solid #409eff;
  padding-left: 10px;
}

.summary-body .summary-h4:first-child {
  margin-top: 0;
}

.summary-body .summary-strong {
  color: #10b981;
  font-weight: 600;
}

.summary-body .summary-li {
  margin-left: 18px;
  margin-bottom: 4px;
  list-style-type: disc;
}

.summary-body br {
  content: "";
  display: block;
  margin: 2px 0;
}

/* 图表区域 */
.chart-container {
  width: 100%;
  height: 320px;
  min-height: 320px;
}

/* 表格区域 */
.table-wrapper {
  overflow-x: auto;
}

.table-controls {
  display: flex;
  align-items: center;
  gap: 12px;
}

.total-count {
  font-size: 12px;
  color: rgba(255, 255, 255, 0.45);
  font-weight: 400;
}

.result-pagination {
  padding: 10px 14px;
  justify-content: flex-end;
  background: rgba(255, 255, 255, 0.015);
}

/* 错误区域 */
.error-block {
  background: rgba(245, 108, 108, 0.08);
  border-color: rgba(245, 108, 108, 0.2);
}

.error-body {
  padding: 12px 14px;
  font-size: 13px;
  color: #f89898;
  line-height: 1.6;
}

/* 输入区域 */
.input-area {
  display: flex;
  gap: 12px;
  align-items: flex-end;
  padding: 16px 24px;
  border-top: 1px solid rgba(255, 255, 255, 0.08);
  background: rgba(255, 255, 255, 0.012);
  flex-shrink: 0;
}

.input-area :deep(.el-textarea__inner) {
  background: rgba(255, 255, 255, 0.04) !important;
  border: 1px solid rgba(255, 255, 255, 0.1) !important;
  border-radius: 12px !important;
  color: #e5e7eb !important;
  padding: 12px 14px !important;
}

.input-area :deep(.el-textarea__inner:focus) {
  border-color: rgba(64, 158, 255, 0.4) !important;
  box-shadow: 0 0 0 3px rgba(64, 158, 255, 0.08) !important;
}

.send-btn {
  min-width: 100px;
  height: 44px;
}

/* 表格深色覆盖 */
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
:deep(.el-pagination .btn-prev),
:deep(.el-pagination .btn-next),
:deep(.el-pagination .number) {
  background: transparent !important;
  color: rgba(255, 255, 255, 0.6) !important;
}
:deep(.el-select-dropdown__item.selected),
:deep(.el-select-dropdown__item.is-hovering),
:deep(.el-select-dropdown__item.selected.is-hovering) {
  background: rgba(64, 158, 255, 0.25) !important;
  /* color: #fff !important; */
}

/* GPT-like light overrides */
.text2sql-chat-page {
  color: var(--app-text);
}

.chat-sidebar {
  width: 270px;
  gap: 10px;
}

.sidebar-header h3,
.section-title,
.chat-main-header h4 {
  color: var(--app-text) !important;
  font-weight: 700;
  letter-spacing: -0.02em;
}

.sidebar-desc,
.empty-note,
.history-meta,
.chat-main-header p,
.loading-block,
.total-count {
  color: var(--app-text-muted) !important;
}

.sidebar-section,
.chat-main,
.section-block {
  background: rgba(255, 255, 255, 0.86) !important;
  border: 1px solid var(--app-border) !important;
  box-shadow: var(--app-shadow-soft);
}

.sidebar-section {
  border-radius: 18px;
  padding: 12px;
}

.history-item {
  padding: 8px 10px;
  background: #f7f7f4 !important;
  border: 1px solid transparent !important;
  border-radius: 14px;
}

.history-item:hover {
  background: #ffffff !important;
  border-color: var(--app-border) !important;
}

.history-item.active {
  background: var(--app-brand-soft) !important;
  border-color: rgba(16, 163, 127, 0.28) !important;
}

.history-question {
  color: var(--app-text) !important;
}

.chat-main {
  border-radius: 22px;
}

.chat-main-header,
.block-header,
.input-area {
  background: #ffffff !important;
  border-color: var(--app-border) !important;
}

.result-area,
.result-pagination {
  background: #fbfbf8 !important;
}

.question-bar {
  background: linear-gradient(135deg, #eaf7f2, #f7f7f4) !important;
  border: 1px solid #cfe8df !important;
  border-radius: 16px;
  color: var(--app-text) !important;
}

.question-bar .el-icon,
.loading-block .is-loading {
  color: var(--app-brand) !important;
}

.block-title {
  color: var(--app-text-muted) !important;
  font-weight: 700;
}

.sql-pre {
  background: #f6f6f1 !important;
  color: #174235 !important;
}

.summary-body {
  color: var(--app-text) !important;
}

.summary-body .summary-h4 {
  color: var(--app-brand-deep) !important;
  border-left-color: var(--app-brand) !important;
}

.summary-body .summary-strong {
  color: var(--app-brand-deep) !important;
}

.error-block {
  background: #fff4f2 !important;
  border-color: rgba(217, 45, 32, 0.18) !important;
}

.error-body {
  color: var(--app-danger) !important;
}

.input-area :deep(.el-textarea__inner) {
  background: #ffffff !important;
  border-color: var(--app-border) !important;
  color: var(--app-text) !important;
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

:deep(.el-pagination .btn-prev),
:deep(.el-pagination .btn-next),
:deep(.el-pagination .number) {
  background: #ffffff !important;
  color: var(--app-text-muted) !important;
}

@media (max-width: 960px) {
  .text2sql-chat-page {
    flex-direction: column;
  }

  .chat-sidebar {
    width: 100%;
  }

  .history-list {
    max-height: 220px;
  }
}
</style>

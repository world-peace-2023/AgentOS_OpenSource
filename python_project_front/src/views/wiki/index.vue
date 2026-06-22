<template>
  <div class="wiki-page">
    <section class="wiki-hero">
      <div>
        <p class="eyebrow">Curated Knowledge</p>
        <h1>Wiki 知识</h1>
        <span>维护术语、制度、流程和标准答案。已发布内容会成为 Agent 可引用的高置信知识。</span>
      </div>
      <div class="hero-actions">
        <el-button :icon="FolderAdd" @click="categoryVisible = true">新建分类</el-button>
        <el-button type="primary" :icon="Plus" @click="openEntryDialog()">新建条目</el-button>
      </div>
    </section>

    <section class="wiki-grid">
      <aside class="category-panel">
        <div class="panel-title">
          <span>分类</span>
          <el-button text :icon="Refresh" @click="loadAll">刷新</el-button>
        </div>
        <button :class="['category-item', { active: selectedCategoryId === null }]" @click="selectCategory(null)">
          <strong>全部条目</strong>
          <span>{{ total }} 个条目</span>
        </button>
        <button
          v-for="item in categories"
          :key="item.id"
          :class="['category-item', { active: selectedCategoryId === item.id }]"
          @click="selectCategory(item.id)"
        >
          <strong>{{ item.name }}</strong>
          <span>{{ item.description || "暂无描述" }}</span>
        </button>
        <el-empty v-if="!loading && categories.length === 0" description="暂无分类" :image-size="64" />
      </aside>

      <main class="entry-panel">
        <div class="toolbar">
          <div class="search-box">
            <el-input
              v-model="keyword"
              :prefix-icon="Search"
              clearable
              placeholder="搜索标题、摘要或正文，比如：年假放几天"
              @keyup.enter="loadEntries"
              @clear="loadEntries"
            />
            <el-select v-model="status" class="status-filter" @change="loadEntries">
              <el-option label="全部状态" value="" />
              <el-option label="已发布" value="published" />
              <el-option label="草稿" value="draft" />
              <el-option label="归档" value="archived" />
            </el-select>
            <el-button type="primary" @click="loadEntries">搜索</el-button>
          </div>
          <span v-if="keyword" class="search-hint">正在检索相关条目与正文片段</span>
        </div>

        <div v-loading="loading" class="entry-list">
          <article
            v-for="item in entries"
            :key="item.id"
            :class="['entry-card', { active: selectedEntry?.id === item.id }]"
            @click="openDetail(item.id)"
          >
            <div class="entry-head">
              <h3>{{ item.title }}</h3>
              <el-tag :type="statusType(item.status)" effect="plain">{{ statusLabel(item.status) }}</el-tag>
            </div>
            <p>{{ item.summary || item.snippet || "暂无摘要" }}</p>
            <div v-if="keyword && item.matched_snippet" class="match-snippet">
              <span>命中片段</span>
              <p v-html="highlightSnippet(item.matched_snippet)"></p>
            </div>
            <div class="entry-meta">
              <span>{{ formatDate(item.updated_at || item.created_at) }}</span>
              <span v-if="item.tags?.length">{{ item.tags.join(" / ") }}</span>
              <span v-else>未设置标签</span>
            </div>
          </article>
          <el-empty v-if="!loading && entries.length === 0" description="没有找到 Wiki 条目" :image-size="90" />
        </div>

        <el-pagination
          v-if="total > pageSize"
          v-model:current-page="page"
          :page-size="pageSize"
          :total="total"
          layout="prev, pager, next"
          @current-change="loadEntries"
        />
      </main>

      <aside class="detail-panel">
        <template v-if="selectedEntry">
          <div class="detail-head">
            <div>
              <el-tag :type="statusType(selectedEntry.status)" effect="plain">{{ statusLabel(selectedEntry.status) }}</el-tag>
              <h2>{{ selectedEntry.title }}</h2>
            </div>
            <el-dropdown trigger="click" @command="handleEntryCommand">
              <el-button circle :icon="MoreFilled" />
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item command="edit" :icon="Edit">编辑</el-dropdown-item>
                  <el-dropdown-item command="reindex" :icon="Refresh">重建语义索引</el-dropdown-item>
                  <el-dropdown-item command="versions" :icon="Clock">历史版本</el-dropdown-item>
                  <el-dropdown-item command="delete" :icon="Delete">删除</el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
          </div>
          <p class="summary">{{ selectedEntry.summary || "暂无摘要" }}</p>
          <div class="tag-row">
            <el-tag v-for="tag in selectedEntry.tags || []" :key="tag" effect="plain">{{ tag }}</el-tag>
          </div>
          <div class="markdown-preview detail-preview" v-html="renderMarkdown(selectedEntry.content)"></div>
        </template>
        <div v-else class="empty-detail">
          <el-icon><Notebook /></el-icon>
          <strong>选择一个条目查看详情</strong>
          <span>Wiki 更适合维护稳定、结构化、经常复用的知识。</span>
        </div>
      </aside>
    </section>

    <el-dialog v-model="categoryVisible" title="新建分类" width="420px" destroy-on-close>
      <el-form label-position="top">
        <el-form-item label="分类名称">
          <el-input v-model="categoryForm.name" maxlength="100" show-word-limit />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="categoryForm.description" type="textarea" :rows="3" maxlength="500" show-word-limit />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="categoryVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="saveCategory">创建</el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="entryVisible"
      :title="entryForm.id ? '编辑 Wiki 条目' : '新建 Wiki 条目'"
      width="min(1180px, 94vw)"
      destroy-on-close
      class="wiki-editor-dialog"
      @closed="stopAutosave"
    >
      <div class="editor-layout">
        <section class="editor-meta">
          <el-form label-position="top">
            <el-form-item label="标题">
              <el-input v-model="entryForm.title" maxlength="200" show-word-limit @input="scheduleAutosave" />
            </el-form-item>
            <el-form-item label="分类">
              <el-select v-model="entryForm.category_id" clearable placeholder="不选择分类" style="width: 100%" @change="scheduleAutosave">
                <el-option v-for="item in categories" :key="item.id" :label="item.name" :value="item.id" />
              </el-select>
            </el-form-item>
            <el-form-item label="摘要">
              <el-input v-model="entryForm.summary" type="textarea" :rows="3" maxlength="500" show-word-limit @input="scheduleAutosave" />
            </el-form-item>
            <el-form-item label="标签">
              <el-input v-model="tagText" placeholder="多个标签用逗号分隔" @input="scheduleAutosave" />
            </el-form-item>
            <el-form-item label="状态">
              <el-radio-group v-model="entryForm.status" @change="scheduleAutosave">
                <el-radio-button label="published">发布</el-radio-button>
                <el-radio-button label="draft">草稿</el-radio-button>
                <el-radio-button label="archived">归档</el-radio-button>
              </el-radio-group>
            </el-form-item>
            <div class="autosave-note">
              <el-icon><Clock /></el-icon>
              <span>{{ autosaveText }}</span>
            </div>
          </el-form>
        </section>

        <section class="editor-main">
          <div class="editor-toolbar">
            <button v-for="item in markdownTools" :key="item.label" type="button" @click="insertMarkdown(item.before, item.after)">
              {{ item.label }}
            </button>
            <span>支持 Markdown：标题、加粗、列表、表格、代码块、链接</span>
          </div>
          <div class="editor-split">
            <div class="markdown-editor">
              <textarea
                ref="contentTextarea"
                v-model="entryForm.content"
                placeholder="在这里维护标准知识。建议使用清晰标题、步骤列表和表格，让 Agent 更容易引用。"
                @input="scheduleAutosave"
              />
            </div>
            <div class="markdown-preview" v-html="renderMarkdown(entryForm.content || previewPlaceholder)"></div>
          </div>
        </section>
      </div>
      <template #footer>
        <el-button @click="entryVisible = false">取消</el-button>
        <el-button v-if="hasDraft" @click="restoreDraft">恢复本地草稿</el-button>
        <el-button type="primary" :loading="saving" @click="saveEntry">保存</el-button>
      </template>
    </el-dialog>

    <el-drawer v-model="versionVisible" title="历史版本" size="420px">
      <div v-loading="versionLoading" class="version-list">
        <article v-for="item in versions" :key="item.id" class="version-card">
          <div>
            <strong>版本 {{ item.version_no }}</strong>
            <span>{{ formatDate(item.created_at) }}</span>
          </div>
          <p>{{ item.change_note || "自动保存的历史快照" }}</p>
          <el-button size="small" type="primary" plain @click="restoreVersion(item)">恢复此版本</el-button>
        </article>
        <el-empty v-if="!versionLoading && versions.length === 0" description="暂无历史版本" :image-size="72" />
      </div>
    </el-drawer>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, ref } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import { Clock, Delete, Edit, FolderAdd, MoreFilled, Notebook, Plus, Refresh, Search } from "@element-plus/icons-vue";
import {
  createWikiCategory,
  createWikiEntry,
  deleteWikiEntry,
  getWikiCategories,
  getWikiEntries,
  getWikiEntry,
  getWikiEntryVersions,
  rebuildWikiEntryIndex,
  restoreWikiEntryVersion,
  updateWikiEntry,
} from "../../api/wiki";

const categories = ref([]);
const entries = ref([]);
const selectedEntry = ref(null);
const selectedCategoryId = ref(null);
const keyword = ref("");
const status = ref("published");
const page = ref(1);
const pageSize = 12;
const total = ref(0);
const loading = ref(false);
const saving = ref(false);
const categoryVisible = ref(false);
const entryVisible = ref(false);
const versionVisible = ref(false);
const versionLoading = ref(false);
const versions = ref([]);
const categoryForm = ref({ name: "", description: "" });
const tagText = ref("");
const autosaveText = ref("尚未自动保存");
const contentTextarea = ref(null);
const autosaveTimer = ref(null);
const entryForm = ref(createEmptyEntry());

const previewPlaceholder = "# 知识预览\n\n在左侧输入正文后，这里会实时展示排版效果。";
const markdownTools = [
  { label: "H2", before: "\n## ", after: "" },
  { label: "加粗", before: "**", after: "**" },
  { label: "列表", before: "\n- ", after: "" },
  { label: "引用", before: "\n> ", after: "" },
  { label: "代码", before: "\n```\n", after: "\n```" },
  { label: "表格", before: "\n| 字段 | 说明 |\n| --- | --- |\n|  |  |\n", after: "" },
  { label: "链接", before: "[说明文字](", after: ")" },
];

const draftKey = computed(() => `wiki_draft_${entryForm.value.id || "new"}_${selectedCategoryId.value || "all"}`);
const hasDraft = computed(() => Boolean(localStorage.getItem(draftKey.value)));

function createEmptyEntry() {
  return {
    id: null,
    title: "",
    summary: "",
    content: "",
    category_id: null,
    tags: [],
    status: "published",
  };
}

function statusLabel(value) {
  const map = { published: "已发布", draft: "草稿", archived: "归档" };
  return map[value] || value || "未知";
}

function statusType(value) {
  const map = { published: "success", draft: "info", archived: "warning" };
  return map[value] || "info";
}

function formatDate(value) {
  if (!value) return "刚刚";
  return new Date(value).toLocaleString("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function renderInline(text) {
  return escapeHtml(text)
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" target="_blank" rel="noreferrer">$1</a>');
}

function searchTerms() {
  const rawTerms = String(keyword.value || "")
    .split(/[\s，。！？；：、,.!?;:]+/)
    .map((item) => item.trim())
    .filter((item) => item.length >= 2);
  const terms = new Set(rawTerms);
  rawTerms.forEach((term) => {
    const compact = term.replace(/\s+/g, "");
    for (let size = Math.min(4, compact.length); size >= 2; size -= 1) {
      for (let index = 0; index <= compact.length - size; index += 1) {
        terms.add(compact.slice(index, index + size));
      }
    }
  });
  return Array.from(terms).sort((a, b) => b.length - a.length).slice(0, 12);
}

function highlightSnippet(text) {
  let html = escapeHtml(text || "");
  for (const term of searchTerms()) {
    const escaped = term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    html = html.replace(new RegExp(`(${escaped})`, "gi"), "<mark>$1</mark>");
  }
  return html;
}

function renderMarkdown(content) {
  const lines = String(content || "").split(/\r?\n/);
  const html = [];
  let inCode = false;
  let codeLines = [];
  let tableLines = [];

  function flushTable() {
    if (tableLines.length < 2) {
      tableLines.forEach((line) => html.push(`<p>${renderInline(line)}</p>`));
      tableLines = [];
      return;
    }
    const rows = tableLines.filter((line) => !/^\|\s*-+/.test(line));
    html.push("<table>");
    rows.forEach((line, index) => {
      const cells = line.split("|").slice(1, -1).map((cell) => `<${index === 0 ? "th" : "td"}>${renderInline(cell.trim())}</${index === 0 ? "th" : "td"}>`);
      html.push(`<tr>${cells.join("")}</tr>`);
    });
    html.push("</table>");
    tableLines = [];
  }

  for (const line of lines) {
    if (line.trim().startsWith("```")) {
      if (inCode) {
        html.push(`<pre><code>${escapeHtml(codeLines.join("\n"))}</code></pre>`);
        codeLines = [];
        inCode = false;
      } else {
        flushTable();
        inCode = true;
      }
      continue;
    }
    if (inCode) {
      codeLines.push(line);
      continue;
    }
    if (/^\|.+\|$/.test(line.trim())) {
      tableLines.push(line.trim());
      continue;
    }
    flushTable();
    if (!line.trim()) {
      html.push("<br />");
    } else if (/^###\s+/.test(line)) {
      html.push(`<h3>${renderInline(line.replace(/^###\s+/, ""))}</h3>`);
    } else if (/^##\s+/.test(line)) {
      html.push(`<h2>${renderInline(line.replace(/^##\s+/, ""))}</h2>`);
    } else if (/^#\s+/.test(line)) {
      html.push(`<h1>${renderInline(line.replace(/^#\s+/, ""))}</h1>`);
    } else if (/^\s*[-*]\s+/.test(line)) {
      html.push(`<p class="md-list">• ${renderInline(line.replace(/^\s*[-*]\s+/, ""))}</p>`);
    } else if (/^>\s+/.test(line)) {
      html.push(`<blockquote>${renderInline(line.replace(/^>\s+/, ""))}</blockquote>`);
    } else {
      html.push(`<p>${renderInline(line)}</p>`);
    }
  }
  flushTable();
  if (inCode) html.push(`<pre><code>${escapeHtml(codeLines.join("\n"))}</code></pre>`);
  return html.join("");
}

function resetEntryForm() {
  entryForm.value = createEmptyEntry();
  entryForm.value.category_id = selectedCategoryId.value;
  tagText.value = "";
  autosaveText.value = "尚未自动保存";
}

async function loadCategories() {
  const res = await getWikiCategories();
  categories.value = res.data?.data || [];
}

async function loadEntries() {
  loading.value = true;
  try {
    const res = await getWikiEntries({
      keyword: keyword.value || undefined,
      category_id: selectedCategoryId.value || undefined,
      status: status.value || undefined,
      page: page.value,
      page_size: pageSize,
    });
    const payload = res.data?.data || {};
    entries.value = payload.items || [];
    total.value = payload.total || 0;
    if (entries.value.length && !selectedEntry.value) await openDetail(entries.value[0].id);
  } finally {
    loading.value = false;
  }
}

async function loadAll() {
  await loadCategories();
  await loadEntries();
}

function selectCategory(categoryId) {
  selectedCategoryId.value = categoryId;
  selectedEntry.value = null;
  page.value = 1;
  loadEntries();
}

async function openDetail(entryId) {
  const res = await getWikiEntry(entryId);
  selectedEntry.value = res.data?.data || null;
}

function openEntryDialog(item = null) {
  stopAutosave();
  if (!item) {
    resetEntryForm();
  } else {
    entryForm.value = {
      id: item.id,
      title: item.title || "",
      summary: item.summary || "",
      content: item.content || "",
      category_id: item.category_id || null,
      tags: item.tags || [],
      status: item.status || "published",
    };
    tagText.value = entryForm.value.tags.join(", ");
    autosaveText.value = "正在编辑已保存条目";
  }
  entryVisible.value = true;
}

function scheduleAutosave() {
  stopAutosave();
  autosaveText.value = "将在 1 秒后自动保存到本地草稿";
  autosaveTimer.value = window.setTimeout(() => {
    localStorage.setItem(draftKey.value, JSON.stringify({ ...entryForm.value, tagText: tagText.value, saved_at: new Date().toISOString() }));
    autosaveText.value = `本地草稿已保存：${formatDate(new Date().toISOString())}`;
  }, 1000);
}

function stopAutosave() {
  if (autosaveTimer.value) {
    window.clearTimeout(autosaveTimer.value);
    autosaveTimer.value = null;
  }
}

function restoreDraft() {
  const raw = localStorage.getItem(draftKey.value);
  if (!raw) return;
  const draft = JSON.parse(raw);
  entryForm.value = { ...entryForm.value, ...draft };
  tagText.value = draft.tagText || "";
  autosaveText.value = `已恢复本地草稿：${formatDate(draft.saved_at)}`;
}

function clearDraft() {
  localStorage.removeItem(draftKey.value);
}

function insertMarkdown(before, after) {
  const textarea = contentTextarea.value;
  const start = textarea?.selectionStart ?? entryForm.value.content.length;
  const end = textarea?.selectionEnd ?? start;
  const content = entryForm.value.content || "";
  const selected = content.slice(start, end);
  entryForm.value.content = `${content.slice(0, start)}${before}${selected}${after}${content.slice(end)}`;
  scheduleAutosave();
  nextTick(() => {
    textarea?.focus();
    const cursor = start + before.length + selected.length;
    textarea?.setSelectionRange(cursor, cursor);
  });
}

async function saveCategory() {
  if (!categoryForm.value.name.trim()) {
    ElMessage.warning("请先填写分类名称");
    return;
  }
  saving.value = true;
  try {
    await createWikiCategory(categoryForm.value);
    ElMessage.success("分类已创建");
    categoryVisible.value = false;
    categoryForm.value = { name: "", description: "" };
    await loadCategories();
  } finally {
    saving.value = false;
  }
}

function buildEntryPayload() {
  return {
    ...entryForm.value,
    category_id: entryForm.value.category_id || null,
    tags: tagText.value.split(/[,，]/).map((item) => item.trim()).filter(Boolean),
  };
}

async function saveEntry() {
  if (!entryForm.value.title.trim() || !entryForm.value.content.trim()) {
    ElMessage.warning("标题和正文不能为空");
    return;
  }
  saving.value = true;
  try {
    const payload = buildEntryPayload();
    if (payload.id) {
      await updateWikiEntry(payload.id, payload);
      ElMessage.success("条目已更新，并已记录历史版本");
    } else {
      await createWikiEntry(payload);
      ElMessage.success("条目已创建");
    }
    clearDraft();
    entryVisible.value = false;
    selectedEntry.value = null;
    await loadEntries();
  } finally {
    saving.value = false;
  }
}

async function openVersions() {
  if (!selectedEntry.value) return;
  versionVisible.value = true;
  versionLoading.value = true;
  try {
    const res = await getWikiEntryVersions(selectedEntry.value.id);
    versions.value = res.data?.data || [];
  } finally {
    versionLoading.value = false;
  }
}

async function restoreVersion(item) {
  if (!selectedEntry.value) return;
  await ElMessageBox.confirm(`确定恢复到版本 ${item.version_no} 吗？当前内容会先保存为一个历史快照。`, "恢复历史版本", {
    confirmButtonText: "恢复",
    cancelButtonText: "取消",
    type: "warning",
  });
  await restoreWikiEntryVersion(selectedEntry.value.id, item.id);
  ElMessage.success("已恢复历史版本");
  versionVisible.value = false;
  await openDetail(selectedEntry.value.id);
  await loadEntries();
}

async function handleEntryCommand(command) {
  if (!selectedEntry.value) return;
  if (command === "edit") {
    openEntryDialog(selectedEntry.value);
    return;
  }
  if (command === "versions") {
    openVersions();
    return;
  }
  if (command === "reindex") {
    const res = await rebuildWikiEntryIndex(selectedEntry.value.id);
    if (res.data?.data?.indexed) {
      ElMessage.success("语义索引已重建");
    } else {
      ElMessage.warning("条目已保存，但暂未生成语义索引，请检查 Embedding 模型是否可用");
    }
    return;
  }
  if (command === "delete") {
    await ElMessageBox.confirm(`确定删除「${selectedEntry.value.title}」吗？`, "删除确认", {
      confirmButtonText: "删除",
      cancelButtonText: "取消",
      type: "warning",
    });
    await deleteWikiEntry(selectedEntry.value.id);
    ElMessage.success("条目已删除");
    selectedEntry.value = null;
    await loadEntries();
  }
}

onMounted(loadAll);
</script>

<style scoped>
.wiki-page {
  display: grid;
  gap: 18px;
  width: 100%;
  min-height: calc(100vh - 106px);
}

.wiki-hero,
.category-panel,
.entry-panel,
.detail-panel {
  border: 1px solid var(--app-border);
  background: #fff;
  box-shadow: var(--app-shadow-soft);
}

.wiki-hero {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 20px;
  padding: 28px;
  border-radius: 24px;
}

.eyebrow {
  margin: 0 0 10px;
  color: var(--app-brand);
  font-size: 12px;
  font-weight: 900;
  letter-spacing: 0.16em;
  text-transform: uppercase;
}

.wiki-hero h1 {
  margin: 0;
  color: var(--app-text);
  font-size: clamp(34px, 5vw, 52px);
  letter-spacing: -0.05em;
}

.wiki-hero span,
.category-item span,
.entry-card p,
.entry-meta,
.summary,
.empty-detail span {
  color: var(--app-text-muted);
  line-height: 1.65;
}

.hero-actions,
.panel-title,
.entry-head,
.detail-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.wiki-grid {
  display: grid;
  grid-template-columns: 260px minmax(420px, 1fr) 390px;
  gap: 18px;
  min-height: 0;
}

.category-panel,
.entry-panel,
.detail-panel {
  min-height: 640px;
  border-radius: 22px;
  padding: 16px;
}

.entry-panel {
  display: grid;
  grid-template-rows: auto minmax(0, 1fr) auto;
  gap: 14px;
}

.panel-title {
  margin-bottom: 14px;
  color: var(--app-text);
  font-weight: 800;
}

.category-item,
.entry-card {
  width: 100%;
  border: 1px solid var(--app-border);
  background: #fbfbf8;
  color: var(--app-text);
  cursor: pointer;
  text-align: left;
  transition: border-color 0.18s ease, background 0.18s ease, transform 0.18s ease;
}

.category-item {
  display: grid;
  gap: 4px;
  margin-bottom: 8px;
  padding: 13px;
  border-radius: 16px;
}

.category-item:hover,
.category-item.active,
.entry-card:hover,
.entry-card.active {
  border-color: var(--app-brand);
  background: var(--app-brand-soft);
}

.toolbar {
  padding: 10px;
  border: 1px solid var(--app-border);
  border-radius: 20px;
  background: #fbfbf8;
}

.search-box {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 128px 92px;
  gap: 10px;
  align-items: center;
}

.search-box :deep(.el-input__wrapper),
.search-box :deep(.el-select__wrapper) {
  min-height: 42px;
  border-radius: 14px;
  background: #fff;
  box-shadow: none;
}

.search-box .el-button {
  height: 42px;
  border-radius: 14px;
  box-shadow: 0 10px 22px rgba(16, 163, 127, 0.16);
}

.search-hint {
  display: block;
  margin: 8px 4px 0;
  color: var(--app-text-muted);
  font-size: 12px;
}

.entry-list {
  display: grid;
  gap: 10px;
  align-content: start;
}

.entry-card {
  padding: 16px;
  border-radius: 18px;
}

.entry-card:hover {
  transform: translateY(-2px);
}

.entry-card h3,
.detail-head h2 {
  margin: 0;
  color: var(--app-text);
}

.entry-card p {
  margin: 10px 0 12px;
  font-size: 14px;
}

.match-snippet {
  margin: 12px 0;
  padding: 12px 14px;
  border: 1px solid rgba(16, 163, 127, 0.22);
  border-radius: 16px;
  background: linear-gradient(135deg, rgba(16, 163, 127, 0.08), rgba(255, 255, 255, 0.82));
}

.match-snippet span {
  display: inline-flex;
  margin-bottom: 6px;
  color: var(--app-brand);
  font-size: 12px;
  font-weight: 800;
}

.match-snippet p {
  margin: 0;
  color: var(--app-text);
}

.match-snippet :deep(mark) {
  padding: 0 3px;
  border-radius: 5px;
  background: rgba(16, 163, 127, 0.18);
  color: #075f4b;
  font-weight: 800;
}

.entry-meta {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  font-size: 12px;
}

.detail-head {
  align-items: flex-start;
}

.detail-head h2 {
  margin-top: 12px;
  font-size: 28px;
  letter-spacing: -0.04em;
}

.summary {
  margin: 16px 0;
  padding: 14px;
  border-radius: 16px;
  background: #fbfbf8;
}

.tag-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 16px;
}

.detail-preview {
  max-height: 440px;
  overflow-y: auto;
}

.empty-detail {
  height: 100%;
  display: grid;
  place-items: center;
  align-content: center;
  gap: 10px;
  text-align: center;
}

.empty-detail .el-icon {
  color: var(--app-brand);
  font-size: 42px;
}

.editor-layout {
  display: grid;
  grid-template-columns: 280px minmax(0, 1fr);
  gap: 16px;
}

.editor-meta,
.editor-main {
  border: 1px solid var(--app-border);
  border-radius: 18px;
  background: #fbfbf8;
  padding: 16px;
}

.autosave-note {
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--app-text-muted);
  font-size: 12px;
}

.editor-toolbar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 12px;
}

.editor-toolbar button {
  border: 1px solid var(--app-border);
  border-radius: 10px;
  background: #fff;
  color: var(--app-text);
  cursor: pointer;
  padding: 6px 10px;
}

.editor-toolbar button:hover {
  border-color: var(--app-brand);
  color: var(--app-brand);
}

.editor-toolbar span {
  color: var(--app-text-muted);
  font-size: 12px;
}

.editor-split {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.markdown-editor textarea {
  width: 100%;
  min-height: 520px;
  resize: vertical;
  border: 1px solid var(--app-border);
  border-radius: 16px;
  background: #fff;
  color: var(--app-text);
  padding: 16px;
  font-family: Consolas, Monaco, "Microsoft YaHei", monospace;
  line-height: 1.75;
  outline: none;
}

.markdown-editor textarea:focus {
  border-color: var(--app-brand);
  box-shadow: 0 0 0 3px rgba(16, 163, 127, 0.12);
}

.markdown-preview {
  min-height: 220px;
  border: 1px solid var(--app-border);
  border-radius: 16px;
  background: #fff;
  color: var(--app-text);
  padding: 16px;
  line-height: 1.8;
}

.markdown-preview :deep(h1),
.markdown-preview :deep(h2),
.markdown-preview :deep(h3) {
  margin: 12px 0 8px;
  color: var(--app-text);
}

.markdown-preview :deep(p) {
  margin: 0 0 8px;
}

.markdown-preview :deep(blockquote) {
  margin: 10px 0;
  padding: 10px 12px;
  border-left: 3px solid var(--app-brand);
  border-radius: 10px;
  background: var(--app-brand-soft);
  color: var(--app-text-muted);
}

.markdown-preview :deep(code) {
  padding: 2px 6px;
  border-radius: 6px;
  background: #f1f0eb;
}

.markdown-preview :deep(pre) {
  overflow-x: auto;
  padding: 12px;
  border-radius: 12px;
  background: #202123;
  color: #fff;
}

.markdown-preview :deep(table) {
  width: 100%;
  border-collapse: collapse;
  margin: 12px 0;
}

.markdown-preview :deep(th),
.markdown-preview :deep(td) {
  border: 1px solid var(--app-border);
  padding: 8px 10px;
}

.markdown-preview :deep(th) {
  background: #f5f4ef;
}

.version-list {
  display: grid;
  gap: 10px;
}

.version-card {
  padding: 14px;
  border: 1px solid var(--app-border);
  border-radius: 16px;
  background: #fff;
}

.version-card div {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  color: var(--app-text);
}

.version-card span,
.version-card p {
  color: var(--app-text-muted);
  font-size: 12px;
}

@media (max-width: 1280px) {
  .wiki-grid {
    grid-template-columns: 240px minmax(0, 1fr);
  }

  .detail-panel {
    grid-column: 1 / -1;
    min-height: 360px;
  }
}

@media (max-width: 900px) {
  .wiki-hero,
  .toolbar,
  .editor-layout,
  .editor-split {
    grid-template-columns: 1fr;
    flex-direction: column;
    align-items: stretch;
  }

  .wiki-grid {
    grid-template-columns: 1fr;
  }
}
</style>

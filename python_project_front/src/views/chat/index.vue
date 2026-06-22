<template>
  <div class="plain-chat-page">
    <aside class="chat-sidebar">
      <div class="sidebar-title">
        <span>智能对话</span>
        <el-button circle size="small" :icon="Plus" @click="createNewConversation" />
      </div>

      <div class="conversation-list" v-loading="convLoading">
        <button
          v-for="conv in conversations"
          :key="conv.id"
          :class="['conversation-item', { active: currentConvId === conv.id }]"
          @click="switchConversation(conv.id)"
        >
          <span>{{ conv.title || `对话 ${conv.id}` }}</span>
          <el-dropdown trigger="click" @command="(cmd) => handleConvCommand(cmd, conv)">
            <el-icon class="more" @click.stop><MoreFilled /></el-icon>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="delete" :icon="Delete">删除</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </button>
        <el-empty v-if="!convLoading && conversations.length === 0" description="还没有对话" :image-size="72" />
      </div>
    </aside>

    <main class="chat-main">
      <section ref="messagesRef" class="messages" v-loading="msgLoading">
        <div v-if="messages.length === 0 && !streaming" class="welcome">
          <div class="mark">聊</div>
          <h1>智能对话</h1>
          <p>适合写作、解释、整理思路和日常问答。这里不会自动调用知识库或数据库；需要引用、检索和智能问数时，请进入智能问答。</p>
          <div class="starter-grid">
            <button v-for="item in starters" :key="item" @click="inputMessage = item">{{ item }}</button>
          </div>
        </div>

        <div
          v-for="msg in messages"
          :key="msg.id"
          :class="['message', msg.role]"
        >
          <div class="avatar">{{ msg.role === "user" ? "我" : "AI" }}</div>
          <div class="content">
            <div class="markdown-body" v-html="renderMarkdown(msg.content)"></div>
            <time>{{ formatTime(msg.created_at) }}</time>
          </div>
        </div>

        <div v-if="streaming" class="message assistant">
          <div class="avatar">AI</div>
          <div class="content live">
            <div class="markdown-body" v-html="renderMarkdown(streamContent || '正在思考...')"></div>
            <i class="cursor" />
          </div>
        </div>
      </section>

      <footer class="composer">
        <div class="composer-box">
          <el-input
            v-model="inputMessage"
            type="textarea"
            :rows="2"
            resize="none"
            :disabled="streaming"
            placeholder="问任何普通问题，Shift + Enter 换行"
            @keydown.enter.prevent="handleEnter"
          />
          <el-button
            type="primary"
            :icon="Promotion"
            :loading="streaming"
            :disabled="!inputMessage.trim()"
            @click="sendMessage"
          >
            发送
          </el-button>
        </div>
        <p>智能对话不使用知识库和数据库。需要可追溯答案或智能问数时，建议进入智能问答。</p>
      </footer>
    </main>
  </div>
</template>

<script setup>
import { nextTick, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";
import { Delete, MoreFilled, Plus, Promotion } from "@element-plus/icons-vue";
import {
  createAgentConversation,
  deleteAgentConversation,
  getAgentConversations,
  getAgentMessages,
  sendAgentMessage,
} from "../../api/agent";
import { checkConfigStatus } from "../../api/config";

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

const starters = [
  "帮我把下面这段话整理得更清楚",
  "解释一下 RAG 和智能对话的区别",
  "给我列一个今天的开发计划",
  "把这个问题拆成几个可执行步骤",
];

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
      return `<p>${renderInlineMarkdown(line)}</p>`;
    })
    .join("");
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

function normalizeError(err) {
  const raw = err?.response?.data?.msg || err?.response?.data?.detail || err?.message || "回答生成失败";
  const message = String(raw).replace(/^\[[^\]]+\]\s*/, "").trim();
  if (/timeout|timed out|exceeded|ECONNABORTED/i.test(message)) {
    return "模型响应超时，请稍后重试，或把问题拆小一点。";
  }
  return message || "回答生成失败";
}

function scrollToBottom() {
  const el = messagesRef.value;
  if (!el) return;
  requestAnimationFrame(() => {
    el.scrollTop = el.scrollHeight;
  });
}

async function loadConfigStatus() {
  try {
    const res = await checkConfigStatus();
    llmConfigured.value = Boolean(res.data?.data?.llm?.configured);
  } catch {
    llmConfigured.value = false;
  }
}

async function loadConversations() {
  convLoading.value = true;
  try {
    const res = await getAgentConversations({ conversation_type: "chat" });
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
    messages.value = res.data?.data?.messages || [];
    await nextTick();
    scrollToBottom();
  } finally {
    msgLoading.value = false;
  }
}

async function createNewConversation() {
  try {
    const res = await createAgentConversation({ conversation_type: "chat" });
    const conv = res.data?.data || {};
    if (conv.id) {
      currentConvId.value = conv.id;
      messages.value = [];
      await loadConversations();
    }
  } catch (err) {
    ElMessage.error(err.response?.data?.msg || "创建对话失败");
  }
}

function switchConversation(convId) {
  currentConvId.value = convId;
  loadMessages(convId);
}

async function handleDeleteConv(conv) {
  try {
    await ElMessageBox.confirm("确定删除这个对话吗？", "删除确认", {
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
  await nextTick();
  scrollToBottom();

  try {
    const res = await sendAgentMessage({
      conversation_id: currentConvId.value,
      message: content,
      conversation_type: "chat",
      force_intent: "chat",
    });
    const result = res.data?.data || {};
    if (result.conversation_id) currentConvId.value = result.conversation_id;
    await loadMessages(currentConvId.value);
    await loadConversations();
  } catch (err) {
    messages.value.push({
      id: `local-error-${Date.now()}`,
      role: "assistant",
      content: `这次回答没有生成成功。\n\n原因：${normalizeError(err)}`,
      created_at: new Date().toISOString(),
    });
  } finally {
    messages.value = messages.value.filter((item) => !String(item.id).startsWith("temp-user-"));
    streaming.value = false;
    streamContent.value = "";
    await nextTick();
    scrollToBottom();
  }
}

onMounted(async () => {
  await Promise.all([loadConfigStatus(), loadConversations()]);
});
</script>

<style scoped>
.plain-chat-page {
  display: grid;
  grid-template-columns: 240px minmax(0, 1fr);
  height: calc(100vh - 106px);
  min-height: 0;
  overflow: hidden;
  border: 1px solid var(--line);
  border-radius: 24px;
  background: #fbfbf8;
}

.chat-sidebar {
  min-width: 0;
  border-right: 1px solid var(--line);
  background: #f2f1ec;
}

.sidebar-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  height: 64px;
  padding: 0 14px;
  color: var(--text);
  font-weight: 800;
}

.conversation-list {
  height: calc(100% - 64px);
  overflow-y: auto;
  padding: 10px;
}

.conversation-item {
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

.conversation-item span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.conversation-item:hover,
.conversation-item.active {
  background: #e6e4dd;
}

.more {
  opacity: 0;
}

.conversation-item:hover .more {
  opacity: 1;
}

.chat-main {
  display: grid;
  grid-template-rows: minmax(0, 1fr) auto;
  min-width: 0;
  height: 100%;
}

.messages {
  display: flex;
  flex-direction: column;
  gap: 20px;
  min-height: 0;
  overflow-y: auto;
  padding: 36px clamp(28px, 6vw, 92px);
}

.welcome {
  width: min(760px, 100%);
  margin: auto;
  text-align: center;
}

.mark {
  width: 48px;
  height: 48px;
  display: grid;
  place-items: center;
  margin: 0 auto 18px;
  border-radius: 15px;
  background: #202123;
  color: #fff;
  font-weight: 900;
}

.welcome h1 {
  margin: 0;
  color: var(--text);
  font-size: clamp(34px, 5vw, 54px);
  letter-spacing: -0.04em;
}

.welcome p {
  max-width: 620px;
  margin: 14px auto 0;
  color: var(--muted);
  line-height: 1.8;
}

.starter-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
  margin-top: 26px;
}

.starter-grid button {
  min-height: 58px;
  padding: 0 16px;
  border: 1px solid var(--line);
  border-radius: 16px;
  background: #fff;
  color: var(--text);
  cursor: pointer;
  text-align: left;
}

.starter-grid button:hover {
  background: var(--panel-soft);
}

.message {
  display: flex;
  gap: 12px;
  width: 100%;
  max-width: 1120px;
}

.message.user {
  align-self: flex-end;
  flex-direction: row-reverse;
}

.avatar {
  width: 34px;
  height: 34px;
  display: grid;
  place-items: center;
  flex-shrink: 0;
  border-radius: 999px;
  background: var(--brand);
  color: #fff;
  font-size: 12px;
  font-weight: 800;
}

.message.user .avatar {
  background: #202123;
}

.content {
  max-width: min(720px, 86%);
  padding: 14px 16px;
  border: 1px solid var(--line);
  border-radius: 20px;
  background: #fff;
  color: var(--text);
}

.message.user .content {
  background: #efeee9;
}

.content time {
  display: block;
  margin-top: 8px;
  color: var(--muted-2);
  font-size: 11px;
}

.markdown-body {
  font-size: 15px;
  line-height: 1.8;
}

.markdown-body :deep(p) {
  margin: 0 0 8px;
}

.markdown-body :deep(code) {
  padding: 2px 5px;
  border-radius: 6px;
  background: #f1f0eb;
  font-family: Consolas, Monaco, monospace;
}

.composer {
  padding: 14px clamp(28px, 6vw, 92px) 18px;
  background: linear-gradient(180deg, rgba(251, 251, 248, 0), #fbfbf8 22%);
}

.composer-box {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 108px;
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

.composer-box :deep(.el-textarea__inner) {
  min-height: 54px !important;
  border: none !important;
  background: transparent !important;
  box-shadow: none !important;
}

.composer-box .el-button {
  height: 54px;
  border-radius: 16px;
}

.composer p {
  max-width: 1120px;
  margin: 9px auto 0;
  color: var(--muted-2);
  font-size: 12px;
  text-align: center;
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

@media (max-width: 860px) {
  .plain-chat-page {
    grid-template-columns: 1fr;
    height: calc(100vh - 88px);
  }

  .chat-sidebar {
    display: none;
  }

  .starter-grid,
  .composer-box {
    grid-template-columns: 1fr;
  }

  .content {
    max-width: 100%;
  }
}
</style>

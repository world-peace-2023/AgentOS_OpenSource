<template>
  <div class="knowledge-page">
    <section class="kb-hero">
      <div>
        <p>Knowledge Spaces</p>
        <h2>把文档变成 Agent 可调用的知识现场</h2>
        <span>支持异步管道、Small-to-Big 切片、混合检索与引用追溯。</span>
      </div>
      <el-button type="primary" size="large" :icon="Plus" @click="openCreateDialog">新建知识库</el-button>
    </section>

    <div v-loading="loading" class="kb-grid">
      <article v-for="kb in kbList" :key="kb.id" class="kb-card">
        <div class="kb-top">
          <div class="kb-icon">
            <el-icon><Collection /></el-icon>
          </div>
          <el-tag :type="kb.is_public ? 'success' : kb.is_owner ? 'primary' : 'info'" effect="plain">
            {{ scopeLabel(kb) }}
          </el-tag>
          <el-dropdown trigger="click" @command="(cmd) => handleCommand(cmd, kb)">
            <el-button v-if="kb.is_owner" link :icon="MoreFilled" class="kb-more-btn" />
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="delete" :icon="Delete">删除</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>

        <h3>{{ kb.name }}</h3>
        <p>{{ kb.description || "还没有描述，可以先上传文件建立索引。" }}</p>

        <div class="kb-stats">
          <div>
            <span>文档</span>
            <strong>{{ kb.doc_count || 0 }}</strong>
          </div>
          <div>
            <span>检索</span>
            <strong>Hybrid</strong>
          </div>
        </div>

        <div class="kb-footer">
          <span>创建于 {{ formatDate(kb.created_at) }}</span>
          <el-button text type="primary" @click="$router.push('/home/file')">上传文件</el-button>
        </div>
      </article>

      <button class="kb-card add-card" @click="openCreateDialog">
        <el-icon><Plus /></el-icon>
        <strong>创建新的知识空间</strong>
        <span>为一组文档建立独立检索范围</span>
      </button>
    </div>

    <el-empty v-if="!loading && kbList.length === 0" description="暂无知识库，先创建一个知识空间" />

    <el-dialog
      v-model="createVisible"
      title="新建知识库"
      width="460px"
      :close-on-click-modal="false"
      destroy-on-close
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-position="top">
        <el-form-item label="知识库名称" prop="name">
          <el-input v-model="form.name" placeholder="例如：产品手册、制度流程、项目资料" maxlength="50" show-word-limit />
        </el-form-item>
        <el-form-item label="描述" prop="description">
          <el-input
            v-model="form.description"
            type="textarea"
            :rows="3"
            placeholder="描述这个知识库覆盖的业务范围"
            maxlength="200"
            show-word-limit
          />
        </el-form-item>
        <el-form-item v-if="isAdmin" label="可见范围">
          <el-switch
            v-model="form.is_public"
            active-text="公共知识库"
            inactive-text="个人知识库"
          />
          <p class="form-tip">公共知识库对所有有知识库权限的用户可读，只有管理员或拥有者可以维护文件。</p>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createVisible = false">取消</el-button>
        <el-button type="primary" :loading="creating" @click="confirmCreate">创建</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import { Plus, Collection, MoreFilled, Delete } from "@element-plus/icons-vue";
import { getKbList, createKb, deleteKb } from "../../api/kb";

const loading = ref(false);
const creating = ref(false);
const createVisible = ref(false);
const kbList = ref([]);
const formRef = ref(null);
const userInfo = ref({});
const form = ref({ name: "", description: "", is_public: false });
const isAdmin = computed(() => userInfo.value?.role === "admin" || userInfo.value?.is_admin === true);

const rules = {
  name: [
    { required: true, message: "请输入知识库名称", trigger: "blur" },
    { min: 2, max: 50, message: "长度在 2 到 50 个字符", trigger: "blur" },
  ],
};

function formatDate(dateStr) {
  if (!dateStr) return "—";
  const d = new Date(dateStr);
  return d.toLocaleDateString("zh-CN");
}

function scopeLabel(kb) {
  if (kb.is_public || kb.scope === "public") return "公共";
  if (kb.is_owner) return "个人";
  return "授权";
}

async function loadKbList() {
  loading.value = true;
  try {
    const res = await getKbList();
    kbList.value = res.data?.data || [];
  } finally {
    loading.value = false;
  }
}

function openCreateDialog() {
  form.value = { name: "", description: "", is_public: false };
  createVisible.value = true;
}

async function confirmCreate() {
  const valid = await formRef.value?.validate().catch(() => false);
  if (!valid) return;
  creating.value = true;
  try {
    await createKb(form.value);
    ElMessage.success("创建成功");
    createVisible.value = false;
    await loadKbList();
  } finally {
    creating.value = false;
  }
}

function handleCommand(command, kb) {
  if (command === "delete") handleDelete(kb);
}

async function handleDelete(kb) {
  try {
    await ElMessageBox.confirm(
      `确定要删除知识库 "${kb.name}" 吗？该知识库下的文档关联将被清除。`,
      "删除确认",
      { confirmButtonText: "删除", cancelButtonText: "取消", type: "danger" }
    );
    await deleteKb(kb.id);
    ElMessage.success("删除成功");
    await loadKbList();
  } catch (err) {
    if (err !== "cancel") console.error("删除失败", err);
  }
}

onMounted(() => {
  userInfo.value = JSON.parse(localStorage.getItem("userInfo") || "{}");
  loadKbList();
});
</script>

<style scoped>
.knowledge-page {
  display: grid;
  gap: 20px;
  width: 100%;
  max-width: none;
  margin: 0;
}

.kb-hero {
  display: flex;
  justify-content: space-between;
  gap: 18px;
  align-items: center;
  padding: 24px 28px;
  border: 1px solid var(--line);
  border-radius: 18px;
  background: #fff;
}

.kb-hero p {
  margin: 0 0 8px;
  color: var(--brand);
  font-size: 12px;
  font-weight: 900;
  letter-spacing: 0.14em;
  text-transform: uppercase;
}

.kb-hero h2 {
  margin: 0;
  color: var(--text);
  font-size: 28px;
}

.kb-hero span {
  display: block;
  margin-top: 8px;
  color: var(--muted);
}

.kb-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(285px, 1fr));
  gap: 18px;
}

.kb-card {
  min-height: 238px;
  padding: 18px;
  border: 1px solid var(--line);
  border-radius: 16px;
  background: #fff;
  color: var(--text);
  transition: transform 0.2s ease, border-color 0.2s ease;
}

.kb-card:hover {
  transform: translateY(-4px);
  border-color: var(--line-strong);
}

.kb-top,
.kb-footer,
.kb-stats {
  display: flex;
  align-items: center;
}

.kb-top,
.kb-footer,
.kb-stats {
  justify-content: space-between;
}

.kb-top {
  gap: 10px;
}

.kb-top .el-tag {
  margin-left: auto;
}

.kb-icon {
  width: 48px;
  height: 48px;
  display: grid;
  place-items: center;
  border-radius: 16px;
  color: var(--brand);
  background: #e8f5f1;
}

.kb-more-btn {
  color: var(--muted) !important;
}

.kb-card h3 {
  margin: 18px 0 8px;
  color: var(--text);
  font-size: 18px;
}

.kb-card p {
  min-height: 42px;
  margin: 0;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.6;
}

.form-tip {
  margin: 8px 0 0;
  color: var(--muted);
  font-size: 12px;
  line-height: 1.5;
}

.kb-stats {
  gap: 10px;
  margin-top: 18px;
}

.kb-stats div {
  flex: 1;
  padding: 12px;
  border-radius: 14px;
  background: #fafaf8;
}

.kb-stats span,
.kb-footer span,
.add-card span {
  display: block;
  color: var(--muted-2);
  font-size: 12px;
}

.kb-stats strong {
  display: block;
  margin-top: 4px;
  color: var(--text);
}

.kb-footer {
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px solid var(--line);
}

.add-card {
  display: grid;
  place-items: center;
  gap: 8px;
  border-style: dashed;
  cursor: pointer;
  background: #fafaf8;
}

.add-card .el-icon {
  color: var(--brand);
  font-size: 34px;
}

.add-card strong {
  color: var(--text);
}

@media (max-width: 760px) {
  .kb-hero {
    align-items: flex-start;
    flex-direction: column;
  }
}
</style>

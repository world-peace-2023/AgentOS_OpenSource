<template>
  <div class="permission-page">
    <section class="permission-hero">
      <div>
        <p class="eyebrow">Access Control</p>
        <h1>权限管理</h1>
        <span>管理员可以为每个账号配置可见菜单和可用功能。资源级权限仍在模型配置页里管理。</span>
      </div>
      <el-tag type="success" effect="plain">管理员专属</el-tag>
    </section>

    <section class="permission-grid">
      <aside class="user-card">
        <div class="card-title">
          <span>用户</span>
          <el-button size="small" @click="loadUsers">刷新</el-button>
        </div>
        <div class="user-list" v-loading="userLoading">
          <button
            v-for="user in users"
            :key="user.id"
            :class="['user-item', { active: selectedUserId === user.id }]"
            @click="selectUser(user.id)"
          >
            <strong>{{ user.username }}</strong>
            <span>{{ user.email || user.phone || `ID ${user.id}` }}</span>
            <el-tag v-if="user.role === 'admin'" size="small" type="success">管理员</el-tag>
          </button>
          <el-empty v-if="!userLoading && users.length === 0" description="暂无用户" :image-size="72" />
        </div>
      </aside>

      <main class="permission-card">
        <div class="card-title">
          <div>
            <span>功能权限</span>
            <p>勾选后，用户会看到对应菜单，并允许访问对应后端接口。</p>
          </div>
          <el-button type="primary" :loading="saving" :disabled="!selectedUserId" @click="savePermissions">
            保存权限
          </el-button>
        </div>

        <div v-if="selectedUser" class="selected-user">
          <div class="avatar">{{ selectedUser.username?.charAt(0)?.toUpperCase() }}</div>
          <div>
            <strong>{{ selectedUser.username }}</strong>
            <span>{{ selectedUser.role === "admin" ? "管理员账号默认拥有全部权限" : "普通账号按勾选权限访问" }}</span>
          </div>
        </div>

        <div class="permission-list" v-loading="permissionLoading">
          <el-checkbox-group v-model="checkedKeys" :disabled="selectedUser?.role === 'admin'">
            <article v-for="group in groupedDefinitions" :key="group.key" class="permission-group">
              <h3>{{ group.title }}</h3>
              <div class="permission-options">
                <label v-for="item in group.items" :key="item.key" class="permission-option">
                  <el-checkbox :label="item.key">
                    <strong>{{ item.label }}</strong>
                    <span>{{ item.path }}</span>
                  </el-checkbox>
                </label>
              </div>
            </article>
          </el-checkbox-group>
        </div>
      </main>
    </section>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import { ElMessage } from "element-plus";
import { getUserList } from "../../api/login";
import { getMenuDefinitions, getUserMenuPermissions, updateUserMenuPermissions } from "../../api/permission";

const users = ref([]);
const menuDefinitions = ref([]);
const selectedUserId = ref(null);
const checkedKeys = ref([]);
const userLoading = ref(false);
const permissionLoading = ref(false);
const saving = ref(false);

const groupTitleMap = {
  workspace: "工作区",
  governance: "治理",
  account: "账号",
};

const selectedUser = computed(() => users.value.find((item) => item.id === selectedUserId.value));

const groupedDefinitions = computed(() => {
  const groups = [];
  for (const item of menuDefinitions.value) {
    const groupKey = item.group || "workspace";
    let group = groups.find((current) => current.key === groupKey);
    if (!group) {
      group = { key: groupKey, title: groupTitleMap[groupKey] || groupKey, items: [] };
      groups.push(group);
    }
    group.items.push(item);
  }
  return groups;
});

async function loadUsers() {
  userLoading.value = true;
  try {
    const res = await getUserList();
    users.value = res.data?.data || [];
    if (!selectedUserId.value && users.value.length) {
      await selectUser(users.value[0].id);
    }
  } finally {
    userLoading.value = false;
  }
}

async function loadDefinitions() {
  const res = await getMenuDefinitions();
  menuDefinitions.value = res.data?.data || [];
}

async function selectUser(userId) {
  selectedUserId.value = userId;
  permissionLoading.value = true;
  try {
    const res = await getUserMenuPermissions(userId);
    const permissions = res.data?.data?.permissions || {};
    checkedKeys.value = Object.keys(permissions).filter((key) => permissions[key]);
  } finally {
    permissionLoading.value = false;
  }
}

async function savePermissions() {
  if (!selectedUserId.value) return;
  saving.value = true;
  try {
    const res = await updateUserMenuPermissions(selectedUserId.value, checkedKeys.value);
    const permissions = res.data?.data?.permissions || {};
    checkedKeys.value = Object.keys(permissions).filter((key) => permissions[key]);
    ElMessage.success("权限已保存");
  } finally {
    saving.value = false;
  }
}

onMounted(async () => {
  await loadDefinitions();
  await loadUsers();
});
</script>

<style scoped>
.permission-page {
  display: grid;
  gap: 18px;
  max-width: 1180px;
  margin: 0 auto;
}

.permission-hero,
.user-card,
.permission-card {
  border: 1px solid var(--app-border);
  background: #fff;
  box-shadow: var(--app-shadow-soft);
}

.permission-hero {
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

.permission-hero h1 {
  margin: 0;
  color: var(--app-text);
  font-size: clamp(32px, 5vw, 48px);
  letter-spacing: -0.04em;
}

.permission-hero span,
.card-title p,
.selected-user span,
.permission-option span,
.user-item span {
  color: var(--app-text-muted);
  font-size: 13px;
  line-height: 1.6;
}

.permission-grid {
  display: grid;
  grid-template-columns: 300px minmax(0, 1fr);
  gap: 18px;
}

.user-card,
.permission-card {
  min-height: 560px;
  border-radius: 22px;
  padding: 16px;
}

.card-title {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
  margin-bottom: 16px;
}

.card-title > span,
.card-title div > span {
  color: var(--app-text);
  font-size: 17px;
  font-weight: 800;
}

.user-list {
  display: grid;
  gap: 8px;
}

.user-item {
  display: grid;
  gap: 4px;
  width: 100%;
  padding: 13px;
  border: 1px solid transparent;
  border-radius: 16px;
  background: #f7f7f4;
  color: var(--app-text);
  cursor: pointer;
  text-align: left;
}

.user-item:hover,
.user-item.active {
  border-color: rgba(16, 163, 127, 0.28);
  background: var(--app-brand-soft);
}

.selected-user {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px;
  margin-bottom: 16px;
  border: 1px solid var(--app-border);
  border-radius: 18px;
  background: #fbfbf8;
}

.avatar {
  width: 42px;
  height: 42px;
  display: grid;
  place-items: center;
  border-radius: 999px;
  background: #202123;
  color: #fff;
  font-weight: 900;
}

.selected-user strong {
  display: block;
  color: var(--app-text);
}

.permission-list {
  min-height: 360px;
}

.permission-group {
  padding: 16px;
  margin-bottom: 12px;
  border: 1px solid var(--app-border);
  border-radius: 18px;
  background: #fbfbf8;
}

.permission-group h3 {
  margin: 0 0 12px;
  color: var(--app-text);
  font-size: 15px;
}

.permission-options {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.permission-option {
  display: block;
  padding: 12px;
  border: 1px solid var(--app-border);
  border-radius: 14px;
  background: #fff;
}

.permission-option :deep(.el-checkbox) {
  align-items: flex-start;
  width: 100%;
  height: auto;
  margin: 0;
}

.permission-option :deep(.el-checkbox__label) {
  display: grid;
  gap: 2px;
  color: var(--app-text);
}

.permission-option strong,
.permission-option span {
  display: block;
}

@media (max-width: 900px) {
  .permission-grid,
  .permission-options {
    grid-template-columns: 1fr;
  }
}
</style>

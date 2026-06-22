<template>
  <el-container class="layout-container">
    <el-aside :width="sidebarCollapsed ? '72px' : '212px'" :class="['sidebar', { collapsed: sidebarCollapsed }]">
      <div class="logo-area">
        <div class="logo-icon">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M12 2L2 7l10 5 10-5-10-5z" />
            <path d="M2 17l10 5 10-5" />
            <path d="M2 12l10 5 10-5" />
          </svg>
        </div>
        <div class="logo-copy">
          <span class="logo-text">AgentOS</span>
          <small>{{ isAdmin ? "Administrator" : "Data Intelligence" }}</small>
        </div>
        <el-button
          class="sidebar-collapse-btn"
          circle
          size="small"
          :icon="sidebarCollapsed ? Expand : Fold"
          @click="toggleSidebar"
        />
      </div>

      <el-menu :default-active="$route.path" router class="sidebar-menu">
        <template v-for="group in visibleMenuGroups" :key="group.key">
          <div v-if="group.title" class="menu-section">{{ group.title }}</div>
          <el-menu-item v-for="item in group.items" :key="item.path" :index="item.path">
            <el-icon><component :is="item.icon" /></el-icon>
            <span>{{ item.label }}</span>
          </el-menu-item>
        </template>
      </el-menu>

      <div class="sidebar-footer">
        <span>{{ userInfo.username || "未登录" }}</span>
        <small>{{ isAdmin ? "管理员" : "普通用户" }}</small>
      </div>
    </el-aside>

    <el-container class="main-area">
      <el-header class="top-header">
        <div class="breadcrumb">
          <span class="page-title">{{ pageTitle }}</span>
        </div>
        <div class="header-right">
          <el-tag v-if="isAdmin" type="success" effect="plain">管理员</el-tag>
          <el-dropdown @command="handleCommand" trigger="click" class="user-dropdown">
            <div class="user-info">
              <el-avatar :size="32" class="user-avatar">
                {{ userInfo.username?.charAt(0)?.toUpperCase() || "U" }}
              </el-avatar>
              <span class="user-name">{{ userInfo.username }}</span>
              <el-icon class="dropdown-arrow"><ArrowDown /></el-icon>
            </div>
            <template #dropdown>
              <el-dropdown-menu class="custom-dropdown">
                <el-dropdown-item command="profile">
                  <el-icon><User /></el-icon>个人中心
                </el-dropdown-item>
                <el-dropdown-item v-if="canAccess('/home/config')" command="settings">
                  <el-icon><Setting /></el-icon>模型配置
                </el-dropdown-item>
                <el-dropdown-item divided command="logout">
                  <el-icon><SwitchButton /></el-icon>退出登录
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </el-header>

      <el-main class="page-main" v-loading="permissionLoading">
        <div class="page-content">
          <router-view v-if="!permissionLoading" />
        </div>
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup>
import { computed, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";
import {
  ArrowDown,
  ChatDotRound,
  Collection,
  Connection,
  DataLine,
  Document,
  Expand,
  Fold,
  FolderOpened,
  HomeFilled,
  Lock,
  Notebook,
  Setting,
  SwitchButton,
  User,
  UserFilled,
} from "@element-plus/icons-vue";
import { getMyMenuPermissions } from "../api/permission";

const router = useRouter();
const route = useRoute();
const userInfo = ref({});
const permissionLoading = ref(true);
const permissionMap = ref({});
const isAdmin = ref(false);
const sidebarCollapsed = ref(localStorage.getItem("sidebarCollapsed") === "1");

const menuGroups = [
  {
    key: "main",
    title: "",
    items: [{ key: "home", label: "首页", path: "/home", icon: HomeFilled }],
  },
  {
    key: "workspace",
    title: "工作区",
    items: [
      { key: "knowledge", label: "知识库", path: "/home/knowledge", icon: Collection },
      { key: "file", label: "文件管理", path: "/home/file", icon: FolderOpened },
      { key: "chat", label: "智能对话", path: "/home/chat", icon: ChatDotRound },
      { key: "agent", label: "智能问答", path: "/home/agent", icon: Connection },
      { key: "text2sql", label: "智能问数", path: "/home/text2sql", icon: DataLine },
      { key: "wiki", label: "Wiki 知识", path: "/home/wiki", icon: Notebook },
    ],
  },
  {
    key: "governance",
    title: "治理",
    items: [
      { key: "dictionary", label: "数据字典", path: "/home/dictionary", icon: Document },
      { key: "config", label: "模型配置", path: "/home/config", icon: Setting },
      { key: "permissions", label: "权限管理", path: "/home/permissions", icon: Lock },
      { key: "user", label: "个人中心", path: "/home/user", icon: UserFilled },
    ],
  },
];

const flatMenuItems = computed(() => menuGroups.flatMap((group) => group.items));

const visibleMenuGroups = computed(() =>
  menuGroups
    .map((group) => ({
      ...group,
      items: group.items.filter((item) => permissionMap.value[item.key]),
    }))
    .filter((group) => group.items.length > 0)
);

const pageTitle = computed(() => {
  const item = flatMenuItems.value.find((menu) => menu.path === route.path);
  return item?.label || "AgentOS";
});

function canAccess(path) {
  const item = flatMenuItems.value.find((menu) => menu.path === path);
  return item ? Boolean(permissionMap.value[item.key]) : true;
}

function firstAccessiblePath() {
  return visibleMenuGroups.value[0]?.items?.[0]?.path || "/home/user";
}

function ensureRouteAllowed() {
  if (permissionLoading.value || route.path === "/login") return;
  if (!canAccess(route.path)) {
    ElMessage.warning("当前账号没有访问该功能的权限");
    router.replace(firstAccessiblePath());
  }
}

function toggleSidebar() {
  sidebarCollapsed.value = !sidebarCollapsed.value;
  localStorage.setItem("sidebarCollapsed", sidebarCollapsed.value ? "1" : "0");
}

async function loadPermissions() {
  permissionLoading.value = true;
  try {
    const res = await getMyMenuPermissions();
    const data = res.data?.data || {};
    permissionMap.value = data.permissions || {};
    isAdmin.value = Boolean(data.is_admin);
    userInfo.value = {
      ...JSON.parse(localStorage.getItem("userInfo") || "{}"),
      role: data.role,
      is_admin: Boolean(data.is_admin),
    };
    localStorage.setItem("userInfo", JSON.stringify(userInfo.value));
  } catch (err) {
    console.error("加载权限失败", err);
    permissionMap.value = { user: true };
  } finally {
    permissionLoading.value = false;
    ensureRouteAllowed();
  }
}

onMounted(() => {
  userInfo.value = JSON.parse(localStorage.getItem("userInfo") || "{}");
  loadPermissions();
});

watch(() => route.path, ensureRouteAllowed);

const handleCommand = async (command) => {
  if (command === "logout") {
    try {
      await ElMessageBox.confirm("确定要退出登录吗？", "提示", {
        confirmButtonText: "确定",
        cancelButtonText: "取消",
        type: "warning",
      });
      localStorage.clear();
      ElMessage.success("已退出登录");
      router.push("/login");
    } catch {
      // 鐢ㄦ埛鍙栨秷
    }
  } else if (command === "profile") {
    router.push("/home/user");
  } else if (command === "settings") {
    router.push("/home/config");
  }
};
</script>

<style scoped>
.layout-container {
  height: 100vh;
  background: var(--app-bg);
}

.sidebar {
  display: flex;
  flex-direction: column;
  background: #f0f0ec;
  border-right: 1px solid var(--app-border);
  transition: width 0.22s ease;
}

.logo-area {
  display: flex;
  align-items: center;
  gap: 12px;
  height: 74px;
  padding: 0 18px;
  position: relative;
}

.logo-icon {
  width: 34px;
  height: 34px;
  display: grid;
  place-items: center;
  flex-shrink: 0;
  border-radius: 10px;
  background: #202123;
  color: #fff;
}

.logo-icon svg {
  width: 18px;
  height: 18px;
}

.logo-text {
  display: block;
  color: var(--app-text);
  font-size: 16px;
  font-weight: 800;
}

.sidebar-collapse-btn {
  margin-left: auto;
  border: 1px solid var(--app-border) !important;
  background: #ffffff !important;
  color: var(--app-text) !important;
}

.logo-copy small,
.sidebar-footer small {
  display: block;
  margin-top: 2px;
  color: var(--app-text-soft);
  font-size: 10px;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.sidebar-menu {
  flex: 1;
  padding: 10px;
  border-right: none !important;
  background: transparent !important;
}

.menu-section {
  padding: 14px 12px 6px;
  color: var(--app-text-soft);
  font-size: 11px;
  font-weight: 800;
  letter-spacing: 0.08em;
}

:deep(.sidebar-menu .el-menu-item) {
  height: 46px;
  margin-bottom: 2px;
  border-radius: 11px;
  color: #4b4b47 !important;
  font-size: 14px;
  font-weight: 600;
}

:deep(.sidebar-menu .el-menu-item:hover) {
  background: #e7e7e1 !important;
  color: var(--app-text) !important;
}

:deep(.sidebar-menu .el-menu-item.is-active) {
  background: #e2e2dc !important;
  color: var(--app-text) !important;
}

:deep(.sidebar-menu .el-icon) {
  margin-right: 10px;
  font-size: 18px;
}

.sidebar-footer {
  padding: 15px 18px;
  border-top: 1px solid var(--app-border);
  color: var(--app-text);
  font-size: 13px;
  font-weight: 700;
}

.sidebar.collapsed .logo-area {
  justify-content: center;
  padding: 0;
}

.sidebar.collapsed .logo-copy,
.sidebar.collapsed .menu-section,
.sidebar.collapsed .sidebar-footer,
.sidebar.collapsed :deep(.sidebar-menu .el-menu-item span) {
  display: none;
}

.sidebar.collapsed .sidebar-collapse-btn {
  position: absolute;
  right: -13px;
  top: 22px;
  z-index: 4;
  box-shadow: 0 8px 20px rgba(32, 33, 35, 0.12);
}

.sidebar.collapsed .sidebar-menu {
  padding: 10px 8px;
}

.sidebar.collapsed :deep(.sidebar-menu .el-menu-item) {
  justify-content: center;
  padding: 0 !important;
}

.sidebar.collapsed :deep(.sidebar-menu .el-icon) {
  margin-right: 0;
}

.main-area {
  min-width: 0;
  background: var(--app-bg-soft);
}

.top-header {
  height: 58px !important;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 28px !important;
  border-bottom: 1px solid var(--app-border);
  background: var(--app-bg-soft);
}

.page-title {
  color: var(--app-text);
  font-size: 16px;
  font-weight: 750;
}

.header-right,
.user-info {
  display: flex;
  align-items: center;
}

.header-right {
  gap: 14px;
}

.user-info {
  gap: 10px;
  padding: 4px 10px 4px 4px;
  border-radius: 999px;
  cursor: pointer;
}

.user-info:hover {
  background: var(--app-panel-muted);
}

.user-avatar {
  background: #202123 !important;
  color: #fff !important;
  font-weight: 700;
}

.user-name {
  color: var(--app-text);
  font-size: 14px;
  font-weight: 600;
}

.dropdown-arrow {
  color: var(--app-text-soft);
  font-size: 12px;
}

.page-main {
  padding: 0 !important;
  overflow-y: auto;
}

.page-content {
  min-height: 100%;
  padding: 24px;
  background: var(--app-bg-soft);
}

:deep(.custom-dropdown) {
  padding: 6px !important;
  border-radius: 12px !important;
}

:deep(.custom-dropdown .el-dropdown-menu__item) {
  display: flex;
  align-items: center;
  gap: 10px;
  border-radius: 8px;
  color: var(--app-text) !important;
}
</style>

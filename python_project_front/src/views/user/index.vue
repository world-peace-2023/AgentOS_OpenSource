<template>
  <div class="page-container">
    <div class="page-header">
      <h3>个人中心</h3>
    </div>

    <el-row :gutter="24">
      <el-col :span="8">
        <el-card shadow="never" class="profile-card">
          <div class="profile-avatar">
            <el-avatar :size="80" class="user-avatar-large">
              {{ userInfo.username?.charAt(0)?.toUpperCase() || "U" }}
            </el-avatar>
          </div>
          <div class="profile-name">{{ userInfo.username || "用户" }}</div>
          <div class="profile-meta">
            <div class="meta-item">
              <el-icon><Timer /></el-icon>
              <span>注册时间：{{ formatDate(userInfo.created_at) }}</span>
            </div>
          </div>
        </el-card>
      </el-col>

      <el-col :span="16">
        <el-card shadow="never" class="settings-card">
          <template #header>
            <div class="card-header">
              <span>修改密码</span>
            </div>
          </template>
          <el-form
            ref="pwdFormRef"
            :model="pwdForm"
            :rules="pwdRules"
            label-width="100px"
            class="pwd-form"
          >
            <el-form-item label="原密码" prop="old_password">
              <el-input
                v-model="pwdForm.old_password"
                type="password"
                placeholder="请输入原密码"
                show-password
              />
            </el-form-item>
            <el-form-item label="新密码" prop="new_password">
              <el-input
                v-model="pwdForm.new_password"
                type="password"
                placeholder="请输入新密码"
                show-password
              />
            </el-form-item>
            <el-form-item label="确认密码" prop="confirm_password">
              <el-input
                v-model="pwdForm.confirm_password"
                type="password"
                placeholder="请再次输入新密码"
                show-password
              />
            </el-form-item>
            <el-form-item>
              <el-button type="primary" :loading="pwdLoading" @click="submitChangePassword">
                确认修改
              </el-button>
            </el-form-item>
          </el-form>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, onMounted } from "vue";
import { ElMessage } from "element-plus";
import { Timer } from "@element-plus/icons-vue";
import { getUserInfo, changePassword } from "../../api/login";

const userInfo = ref({});
const pwdLoading = ref(false);
const pwdFormRef = ref(null);
const pwdForm = ref({
  old_password: "",
  new_password: "",
  confirm_password: "",
});

const validateConfirm = (rule, value, callback) => {
  if (value !== pwdForm.value.new_password) {
    callback(new Error("两次输入的密码不一致"));
  } else {
    callback();
  }
};

const pwdRules = {
  old_password: [{ required: true, message: "请输入原密码", trigger: "blur" }],
  new_password: [
    { required: true, message: "请输入新密码", trigger: "blur" },
    { min: 6, message: "密码长度至少 6 位", trigger: "blur" },
  ],
  confirm_password: [
    { required: true, message: "请确认新密码", trigger: "blur" },
    { validator: validateConfirm, trigger: "blur" },
  ],
};

function formatDate(dateStr) {
  if (!dateStr) return "—";
  const d = new Date(dateStr);
  return d.toLocaleDateString("zh-CN");
}

async function loadUserInfo() {
  try {
    const res = await getUserInfo();
    userInfo.value = res.data?.data || {};
    localStorage.setItem("userInfo", JSON.stringify(userInfo.value));
  } catch (err) {
    console.error("加载用户信息失败", err);
  }
}

async function submitChangePassword() {
  const valid = await pwdFormRef.value?.validate().catch(() => false);
  if (!valid) return;
  pwdLoading.value = true;
  try {
    await changePassword({
      old_password: pwdForm.value.old_password,
      new_password: pwdForm.value.new_password,
    });
    ElMessage.success("密码修改成功，请重新登录");
    pwdForm.value = { old_password: "", new_password: "", confirm_password: "" };
    setTimeout(() => {
      localStorage.clear();
      window.location.href = "/login";
    }, 1500);
  } catch (err) {
    console.error("修改密码失败", err);
  } finally {
    pwdLoading.value = false;
  }
}

onMounted(() => {
  loadUserInfo();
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

.profile-card {
  text-align: center;
  padding: 24px 0;
}
.profile-avatar {
  margin-bottom: 16px;
}
.user-avatar-large {
  background: linear-gradient(135deg, #409eff, #722ed1) !important;
  color: #fff !important;
  font-size: 32px;
  font-weight: 600;
}
.profile-name {
  font-size: 18px;
  font-weight: 600;
  color: #fff;
  margin-bottom: 16px;
}
.profile-meta {
  display: flex;
  flex-direction: column;
  gap: 10px;
  align-items: center;
}
.meta-item {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  color: rgba(255, 255, 255, 0.4);
}

.settings-card {
  min-height: 360px;
}
.card-header {
  font-weight: 600;
  color: #fff;
  font-size: 15px;
}
.pwd-form {
  max-width: 480px;
  padding-top: 16px;
}

/* GPT-like light overrides */
.page-container {
  color: var(--app-text);
}

.page-header h3,
.profile-name,
.card-header {
  color: var(--app-text) !important;
  font-weight: 700;
  letter-spacing: -0.02em;
}

.profile-card,
.settings-card {
  border-radius: 22px;
}

.user-avatar-large {
  background: #202123 !important;
  color: #ffffff !important;
  box-shadow: 0 16px 34px rgba(32, 33, 35, 0.16);
}

.meta-item {
  color: var(--app-text-muted) !important;
}

.pwd-form :deep(.el-input__wrapper) {
  background: #ffffff !important;
}

@media (max-width: 900px) {
  :deep(.el-row) {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  :deep(.el-col) {
    max-width: 100%;
    flex: 0 0 100%;
  }
}
</style>

<template>
  <div class="login-page">
    <div class="page-orb page-orb-left"></div>
    <div class="page-orb page-orb-right"></div>

    <section class="intro-panel">
      <div class="brand-mark">
        <span>AI</span>
      </div>
      <p class="eyebrow">AgentOS Workspace</p>
      <h1>把数据、知识库和智能体放进一个干净的工作台。</h1>
      <p class="intro-copy">
        轻量、清晰、可追踪。像和 GPT 对话一样使用系统，同时保留企业项目需要的权限、审计和流程。
      </p>
      <div class="intro-cards">
        <div class="intro-card">
          <strong>智能问数</strong>
          <span>自然语言查询业务数据</span>
        </div>
        <div class="intro-card">
          <strong>RAG</strong>
          <span>知识库检索与问答增强</span>
        </div>
      </div>
    </section>

    <section class="login-card" ref="boxRef">
      <div class="card-heading">
        <div class="mini-logo">⌁</div>
        <div>
          <h2>{{ active === "login" ? "欢迎回来" : "创建账号" }}</h2>
          <p>{{ active === "login" ? "登录后继续进入智能工作台" : "填写信息后即可开始使用" }}</p>
        </div>
      </div>

      <el-tabs v-model="active" class="login-tabs" stretch>
        <el-tab-pane label="登录" name="login">
          <el-form :model="form" :rules="loginRules" ref="loginFormRef" @submit.prevent="login" class="form-body">
            <el-form-item prop="username">
              <el-input
                v-model="form.username"
                placeholder="请输入账号"
                size="large"
                :prefix-icon="User"
                clearable
              />
            </el-form-item>
            <el-form-item prop="password">
              <el-input
                v-model="form.password"
                placeholder="请输入密码"
                type="password"
                size="large"
                :prefix-icon="Lock"
                show-password
                clearable
              />
            </el-form-item>
            <transition name="form-error">
              <div v-if="authError && active === 'login'" class="inline-error">
                <el-icon><CircleCloseFilled /></el-icon>
                <span>{{ authError }}</span>
              </div>
            </transition>
            <el-button
              type="primary"
              size="large"
              :loading="loading"
              class="submit-btn"
              @click="login"
            >
              登录
            </el-button>
          </el-form>
        </el-tab-pane>

        <el-tab-pane label="注册" name="register">
          <el-form :model="regForm" :rules="regRules" ref="regFormRef" @submit.prevent="register" class="form-body">
            <el-form-item prop="username">
              <el-input v-model="regForm.username" placeholder="请输入用户名" size="large" :prefix-icon="User" clearable />
            </el-form-item>
            <el-form-item prop="email">
              <el-input v-model="regForm.email" placeholder="请输入邮箱" size="large" :prefix-icon="Message" clearable />
            </el-form-item>
            <el-form-item prop="phone">
              <el-input v-model="regForm.phone" placeholder="请输入手机号" size="large" :prefix-icon="Phone" clearable />
            </el-form-item>
            <el-form-item prop="password">
              <el-input v-model="regForm.password" placeholder="请输入密码" type="password" size="large" :prefix-icon="Lock" show-password clearable />
            </el-form-item>
            <transition name="form-error">
              <div v-if="authError && active === 'register'" class="inline-error">
                <el-icon><CircleCloseFilled /></el-icon>
                <span>{{ authError }}</span>
              </div>
            </transition>
            <el-button
              type="primary"
              size="large"
              :loading="loading"
              class="submit-btn"
              @click="register"
            >
              注册
            </el-button>
          </el-form>
        </el-tab-pane>
      </el-tabs>

      <p class="login-footer">AI Agent 综合系统 · GPT-like Experience</p>
    </section>
  </div>
</template>

<script setup>
import { ref, onMounted, watch } from "vue";
import { useRouter } from "vue-router";
import { ElMessage } from "element-plus";
import { CircleCloseFilled, User, Lock, Message, Phone } from "@element-plus/icons-vue";
import { loginApi, registerApi } from "../../api/login";

const router = useRouter();
const active = ref("login");
const loading = ref(false);
const loginFormRef = ref(null);
const regFormRef = ref(null);
const boxRef = ref(null);
const authError = ref("");

const form = ref({ username: "", password: "" });
const regForm = ref({ username: "", email: "", phone: "", password: "" });

const loginRules = {
  username: [{ required: true, message: "请输入账号", trigger: "blur" }],
  password: [{ required: true, message: "请输入密码", trigger: "blur" }],
};

const regRules = {
  username: [{ required: true, message: "请输入用户名", trigger: "blur" }],
  email: [
    { required: true, message: "请输入邮箱", trigger: "blur" },
    { type: "email", message: "邮箱格式不正确", trigger: "blur" },
  ],
  phone: [
    { required: true, message: "请输入手机号", trigger: "blur" },
    { pattern: /^1[3-9]\d{9}$/, message: "手机号格式不正确", trigger: "blur" },
  ],
  password: [
    { required: true, message: "请输入密码", trigger: "blur" },
    { min: 6, message: "密码至少 6 位", trigger: "blur" },
  ],
};

const login = async () => {
  if (loading.value) return;
  authError.value = "";
  const valid = await loginFormRef.value?.validate().catch(() => false);
  if (!valid) return;
  loading.value = true;
  try {
    const res = await loginApi(form.value);
    const data = res.data?.data || res.data || {};
    localStorage.setItem("token", data.access_token || "");
    localStorage.setItem("userInfo", JSON.stringify(data));
    ElMessage.success("登录成功");
    router.push("/home");
  } catch (err) {
    const msg = err.response?.data?.msg || err.response?.data?.detail || err.response?.data?.message || "账号或密码错误，请重新输入";
    authError.value = msg;
  } finally {
    loading.value = false;
  }
};

const register = async () => {
  if (loading.value) return;
  authError.value = "";
  const valid = await regFormRef.value?.validate().catch(() => false);
  if (!valid) return;
  loading.value = true;
  try {
    await registerApi(regForm.value);
    ElMessage.success("注册成功，请登录");
    active.value = "login";
    regForm.value = { username: "", email: "", phone: "", password: "" };
  } catch (err) {
    const msg = err.response?.data?.msg || err.response?.data?.detail || err.response?.data?.message || "注册失败，请检查填写信息";
    authError.value = msg;
  } finally {
    loading.value = false;
  }
};

watch(active, () => {
  authError.value = "";
});

onMounted(() => {
  setTimeout(() => boxRef.value?.classList.add("show"), 80);
});
</script>

<style scoped>
.login-page {
  position: relative;
  display: grid;
  grid-template-columns: minmax(320px, 560px) 430px;
  gap: 72px;
  align-items: center;
  justify-content: center;
  min-height: 100vh;
  padding: 48px;
  overflow: hidden;
  background:
    radial-gradient(circle at 12% 16%, rgba(16, 163, 127, 0.12), transparent 32%),
    radial-gradient(circle at 88% 20%, rgba(218, 211, 193, 0.46), transparent 28%),
    linear-gradient(135deg, #fbfbf8 0%, #f7f7f4 52%, #efeee8 100%);
  color: var(--app-text);
}

.page-orb {
  position: absolute;
  border-radius: 999px;
  pointer-events: none;
  filter: blur(8px);
  opacity: 0.58;
}

.page-orb-left {
  width: 220px;
  height: 220px;
  left: -70px;
  bottom: 8%;
  background: rgba(16, 163, 127, 0.12);
}

.page-orb-right {
  width: 300px;
  height: 300px;
  right: -120px;
  top: -80px;
  background: rgba(32, 33, 35, 0.06);
}

.intro-panel,
.login-card {
  position: relative;
  z-index: 1;
}

.brand-mark {
  display: grid;
  place-items: center;
  width: 52px;
  height: 52px;
  margin-bottom: 28px;
  border-radius: 15px;
  background: #202123;
  color: #fff;
  box-shadow: 0 16px 34px rgba(32, 33, 35, 0.16);
  font-weight: 750;
  letter-spacing: -0.04em;
}

.eyebrow {
  margin-bottom: 16px;
  color: var(--app-brand-deep);
  font-size: 13px;
  font-weight: 750;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.intro-panel h1 {
  max-width: 560px;
  margin: 0;
  color: #202123;
  font-size: clamp(38px, 5vw, 64px);
  font-weight: 760;
  line-height: 1.05;
  letter-spacing: -0.055em;
}

.intro-copy {
  max-width: 520px;
  margin: 24px 0 0;
  color: var(--app-text-muted);
  font-size: 16px;
  line-height: 1.9;
}

.intro-cards {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  max-width: 500px;
  margin-top: 34px;
}

.intro-card {
  padding: 16px;
  border: 1px solid rgba(32, 33, 35, 0.08);
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.64);
  box-shadow: 0 12px 28px rgba(32, 33, 35, 0.05);
}

.intro-card strong {
  display: block;
  margin-bottom: 6px;
  color: #202123;
  font-size: 15px;
}

.intro-card span {
  color: var(--app-text-muted);
  font-size: 13px;
}

.login-card {
  width: 100%;
  padding: 34px;
  border: 1px solid rgba(32, 33, 35, 0.1);
  border-radius: 28px;
  background: rgba(255, 255, 255, 0.86);
  box-shadow: 0 28px 70px rgba(32, 33, 35, 0.12);
  backdrop-filter: blur(18px);
  opacity: 0;
  transform: translateY(16px);
  transition: opacity 0.45s ease, transform 0.45s ease;
}

.login-card.show {
  opacity: 1;
  transform: translateY(0);
}

.card-heading {
  display: flex;
  align-items: center;
  gap: 14px;
  margin-bottom: 24px;
}

.mini-logo {
  display: grid;
  place-items: center;
  width: 44px;
  height: 44px;
  border-radius: 14px;
  background: var(--app-brand-soft);
  color: var(--app-brand-deep);
  font-size: 24px;
  font-weight: 800;
}

.card-heading h2 {
  margin: 0;
  color: #202123;
  font-size: 24px;
  letter-spacing: -0.04em;
}

.card-heading p {
  margin: 5px 0 0;
  color: var(--app-text-muted);
  font-size: 13px;
}

.form-body {
  margin-top: 22px;
}

.submit-btn {
  width: 100%;
  height: 48px;
  margin-top: 4px;
  font-size: 15px;
}

.inline-error {
  display: flex;
  align-items: center;
  gap: 8px;
  min-height: 38px;
  margin: -2px 0 12px;
  padding: 9px 12px;
  border: 1px solid rgba(217, 45, 32, 0.18);
  border-radius: 12px;
  background: rgba(217, 45, 32, 0.06);
  color: var(--app-danger);
  font-size: 13px;
  line-height: 1.45;
}

.inline-error .el-icon {
  flex-shrink: 0;
  font-size: 16px;
}

.form-error-enter-active,
.form-error-leave-active {
  transition: opacity 0.18s ease, transform 0.18s ease;
}

.form-error-enter-from,
.form-error-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}

:deep(.login-tabs .el-tabs__header) {
  margin-bottom: 0;
}

:deep(.login-tabs .el-tabs__item) {
  height: 42px;
}

:deep(.el-input__wrapper) {
  padding: 3px 14px !important;
}

:deep(.el-input__inner) {
  height: 42px;
}

.login-footer {
  margin-top: 24px;
  color: var(--app-text-soft);
  font-size: 12px;
  text-align: center;
}

@media (max-width: 1024px) {
  .login-page {
    grid-template-columns: 1fr;
    gap: 28px;
    padding: 32px 20px;
  }

  .intro-panel {
    max-width: 640px;
    margin: 0 auto;
    text-align: center;
  }

  .brand-mark {
    margin-right: auto;
    margin-left: auto;
  }

  .intro-copy,
  .intro-cards {
    margin-right: auto;
    margin-left: auto;
  }

  .login-card {
    max-width: 460px;
    margin: 0 auto;
  }
}

@media (max-width: 560px) {
  .login-page {
    padding: 22px 14px;
  }

  .intro-panel h1 {
    font-size: 34px;
  }

  .intro-cards {
    grid-template-columns: 1fr;
  }

  .login-card {
    padding: 24px;
    border-radius: 22px;
  }
}
</style>

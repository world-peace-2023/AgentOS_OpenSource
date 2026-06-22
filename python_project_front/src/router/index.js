import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  {
    path: '/',
    redirect: '/login'
  },
  {
    path: '/login',
    component: () => import('../views/login/index.vue')
  },
  {
    path: '/home',
    component: () => import('../layouts/Layout.vue'),
    children: [
      { path: '', component: () => import('../views/home/index.vue') },
      { path: 'knowledge', component: () => import('../views/knowledge/index.vue') },
      { path: 'file', component: () => import('../views/file/index.vue') },
      { path: 'chat', component: () => import('../views/chat/index.vue') },
      { path: 'agent', component: () => import('../views/agent/index.vue') },
      { path: 'text2sql', component: () => import('../views/text2sql/index.vue') },
      { path: 'wiki', component: () => import('../views/wiki/index.vue') },
      { path: 'dictionary', component: () => import('../views/dictionary/index.vue') },
      { path: 'config', component: () => import('../views/config/index.vue') },
      { path: 'permissions', component: () => import('../views/permissions/index.vue') },
      { path: 'user', component: () => import('../views/user/index.vue') },
    ]
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

// 登录守卫
function isTokenExpired(token) {
  if (!token) return true;
  try {
    const parts = token.split('.');
    if (parts.length < 2) return false;
    const payload = JSON.parse(atob(parts[1]));
    if (!payload.exp) return false;
    return Date.now() / 1000 > payload.exp;
  } catch (e) {
    return false;
  }
}

router.beforeEach((to, from, next) => {
  const token = localStorage.getItem('token')
  // 如果 token 存在但解析出已过期，清理后跳转登录
  if (token && isTokenExpired(token)) {
    localStorage.removeItem('token')
    localStorage.removeItem('userInfo')
    return next('/login')
  }
  if (to.path === '/login') return next()
  token ? next() : next('/login')
})

export default router

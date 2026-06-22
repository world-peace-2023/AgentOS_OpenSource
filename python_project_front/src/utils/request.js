import axios from 'axios';
import { ElMessage } from 'element-plus';

const request = axios.create({
    baseURL: '/api',
    timeout: 60000,
})

function normalizeErrorMessage(msg) {
    const raw = String(msg || '请求失败');
    const lower = raw.toLowerCase();
    const technicalPatterns = [
        'traceback',
        'exceptiongroup',
        'sqlalchemy',
        'pymysql',
        'psycopg2',
        'sslerror',
        'not_enough_data',
        'connection refused',
        'connectionerror',
        'operationalerror',
        'database',
        'mysql',
    ];
    if (raw.length > 180 || technicalPatterns.some(keyword => lower.includes(keyword))) {
        return '服务暂时不可用，请稍后重试';
    }
    return raw;
}

// 请求拦截器 自动带token
request.interceptors.request.use(
    config => {
        const token = localStorage.getItem('token');
        // 简单的 JWT exp 检查，若解析失败则忽略（后端仍可返回 401）
        function isTokenExpired(t) {
            if (!t) return true;
            try {
                const parts = t.split('.');
                if (parts.length < 2) return false;
                const payload = JSON.parse(atob(parts[1]));
                if (!payload.exp) return false;
                return Date.now() / 1000 > payload.exp;
            } catch (e) {
                return false;
            }
        }

        if (token) {
            if (isTokenExpired(token)) {
                // token 过期，清理并跳转登录
                localStorage.removeItem('token');
                localStorage.removeItem('userInfo');
                ElMessage.error('登录已过期，请重新登录');
                window.location.href = '/login';
                return Promise.reject(new Error('token expired'));
            }
            config.headers['Authorization'] = `Bearer ${token}`;
        }
        return config;
    },
    err => Promise.reject(err)
)


// 响应拦截器 处理错误
request.interceptors.response.use(
    res => res,
    err => {
        const requestUrl = err.config?.url || '';
        const status = err.response?.status;
        const data = err.response?.data;
        const msg = normalizeErrorMessage(data?.msg || data?.detail || data?.message || '请求失败');
        const isAuthPageRequest = requestUrl === '/login' || requestUrl === '/register';
        const isText2SqlQuery = requestUrl === '/text2sql/query' || /\/text2sql\/history\/\d+\/analyze/.test(requestUrl);
        if (isAuthPageRequest) {
            return Promise.reject(err);
        }
        if (status === 401) {
            // 未授权/登录过期，统一处理
            ElMessage.error(msg || 'Token 无效或已过期');
            localStorage.removeItem('token');
            localStorage.removeItem('userInfo');
            // 使用 location.replace 避免回退到受保护页面
            window.location.replace('/login');
            return Promise.reject(err);
        }
        if (isText2SqlQuery) {
            return Promise.reject(err);
        }
        ElMessage.error(msg);
        return Promise.reject(err);
    }
)

export default request;

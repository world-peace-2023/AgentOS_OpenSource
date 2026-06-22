# AI Agent Frontend

这是 RAG Text2SQL AI Agent 项目的前端应用，基于 Vue 3、Vite、Element Plus 和 ECharts 构建。

## 主要页面

- 登录。
- 首页 Dashboard。
- 知识库管理。
- 文件管理。
- RAG 智能对话。
- Text2SQL 智能问数。
- 数据字典。
- 模型配置。
- 个人中心。

## Project Setup

```sh
npm install
```

### Compile and Hot-Reload for Development

```sh
npm run dev
```

### Compile and Minify for Production

```sh
npm run build
```

### Lint with ESLint

```sh
npm run lint
```

## API Proxy

开发环境中，Vite 会把 `/api` 代理到后端：

```text
http://localhost:8000
```

配置文件：

```text
vite.config.js
```

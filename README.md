# GitHub 仓库开源体检诊断系统

## 环境要求

- Python 3.10+
- 包管理工具 pip

## 快速开始

### 1. 安装依赖

```bash
pip install streamlit PyGithub pandas plotly google-generativeai
```

### 2. 启动应用

```bash
streamlit run app.py
```

终端会输出一个本地地址，通常是 `http://localhost:8501`，用浏览器打开即可。

### 3. 使用流程

1. **（可选）配置 Token** — 在左侧边栏填入 GitHub Token 和 Gemini API Key
   - GitHub Token：在 https://github.com/settings/tokens 生成，选 `repo` 和 `public_repo` 权限
   - Gemini API Key：在 https://aistudio.google.com/app/apikey 获取
2. **输入仓库 URL** — 在主页输入框粘贴公开 GitHub 仓库地址，例如 `https://github.com/streamlit/streamlit`
3. **查看指标** — Stars、Forks、Open Issues、License 四大指标自动展示
4. **浏览看板** — 编程语言环形图 + 项目时间线
5. **AI 诊断** — 配置了 Gemini Key 后页面底部会自动生成体检报告

## 注意事项

- 不填 GitHub Token 也能用，但 API 限频仅 60 次/小时
- 不填 Gemini Key 不会报错，只是跳过 AI 诊断模块
- README 超过 3000 字符会自动截断以控制 token 消耗
- AI 报告采用流式输出，无需等待完整响应

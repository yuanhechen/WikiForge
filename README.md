# WikiForge

WikiForge 是一个基于 LLM 的知识编译系统。不同于 RAG 每次查询时重新发现知识，WikiForge 将知识**编译一次、持续维护**，查询时直接使用已编译的结构。

上传包含多种类型文件的文件夹（PDF、图片、Office、HTML、Markdown、音频），系统将其编译为分层、互连、可追溯的 Wiki，支持浏览、搜索、钻取和对话问答。

## 核心特性

- **三层知识表示**：L0（~100 token 摘要，用于向量检索路由）→ L1（~2000 token 概览）→ L2（完整内容，无限制）
- **Agent Loop**：14 个工具的循环调用（文档解析、实体提取、页面生成、交叉引用、矛盾检测等）
- **子代理协调**：Coordinator/Worker 模式处理大型文件夹，Scratchpad 共享实体消歧
- **DAG 无损压缩**：摘要 DAG + 三级压缩升级（Normal → Aggressive → Fallback）+ 过时传播与重压缩
- **三阶段层级检索**：L0 向量搜索 → L1/L2 下钻 → 收敛检测
- **6 项 Lint 检查**：矛盾扫描、孤儿检测、缺失概念、过时信息、交叉引用完整性、数据缺口
- **Answer Filing**：有价值的对话回答回写为新的 Wiki 页面
- **渐进展示 UI**：L0 → L1 → L2 逐层展开，图谱视图（react-force-graph-2d），SSE 流式对话
- **安全**：路径遍历防护、文件类型白名单、大小限制、工具权限控制

## 架构

四层系统：**Storage → Knowledge Compiler → Agent Engine → Web UI**

| 层 | 组件 |
|---|------|
| **Storage** | Raw Store（不可变）、DoclingDocument Store、Wiki Store（L0/L1/L2）、DAG Store（SQLite）、Vector Store（ChromaDB）、Log Store |
| **Knowledge Compiler** | Ingest Pipeline（格式化路由 + Docling 解析 + 端到端 compile()）、Layer Builder（LLM 驱动 L2 + 每目录 L1）、DAG Compressor（递归过时传播 + 重压缩）、Link Engine（语义相似度 + 矛盾检测 + 一致性维护）、Answer Filer |
| **Agent Engine** | Agent Loop（工具调用循环）、14 工具、ToolExecutor（asyncio.gather 并发）、ContextAssembler（fresh tail + evictable prefix）、Coordinator/Worker 子代理 |
| **Web UI** | React + TypeScript、ForceGraph2D 图谱、SSE 流式 Chat、渐进展示 Wiki 浏览器 |

## 快速开始

### 本地开发

```bash
# 后端
cd backend
pip install -e ".[dev]"
uvicorn app.main:app --reload

# 前端
cd frontend
npm install
npm run dev
```

### Docker

```bash
docker-compose up
```

访问 http://localhost:3000

## 配置

复制 `backend/.env.example` 到 `backend/.env` 并设置 API 密钥：

```
LLM_PROVIDER=openai           # 或 anthropic
OPENAI_API_KEY=your-key-here
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4o

# 或使用 Anthropic
# LLM_PROVIDER=anthropic
# ANTHROPIC_API_KEY=your-key-here
# ANTHROPIC_MODEL=claude-sonnet-4-6
```

## API 端点

| 端点 | 方法 | 说明 |
|------|------|------|
| `/upload/` | POST | 上传文件，自动触发编译管道 |
| `/wiki/` | GET | 列出所有类别 |
| `/wiki/{category}` | GET | 列出类别下的页面 |
| `/wiki/{category}/{page_id}` | GET | 获取页面内容（?level=0/1/2） |
| `/chat/` | POST | SSE 流式对话问答 |
| `/search/` | GET | 全文 + 向量搜索 |
| `/graph/` | GET | 知识图谱（节点 + 边） |
| `/lint/{category}` | POST | 运行全部 Lint 检查 |
| `/health` | GET | 健康检查 |

## Agent 工具

| 工具 | 类型 | 说明 |
|------|------|------|
| `docling_parse` | 只读 | 调用 Docling 解析文档 |
| `extract_entities` | 只读 | LLM 提取实体和概念 |
| `generate_l2_page` | 写入 | 生成 L2 完整 Wiki 页面 |
| `generate_l1_overview` | 写入 | 从 L2 生成 L1 概览 |
| `generate_l0_abstract` | 写入 | 从 L1 生成 L0 摘要 |
| `find_cross_refs` | 只读 | 发现页面间交叉引用 |
| `update_cross_refs` | 写入 | 更新页面的 wikilinks |
| `detect_contradictions` | 只读 | 检测页面间矛盾 |
| `wiki_read` | 只读 | 读取 Wiki 页面内容 |
| `wiki_grep` | 只读 | 正则搜索 Wiki |
| `wiki_describe` | 只读 | 获取页面元数据 + 摘要 |
| `wiki_expand` | 子代理 | DAG 钻取到 L2 |
| `wiki_search` | 只读 | L0/L1 向量检索 |
| `write_log` | 写入 | 追加操作日志 |

## 技术栈

| 组件 | 选择 | 理由 |
|------|------|------|
| 后端 | Python 3.12+ / FastAPI | 异步、流式支持，与 Docling/LLM SDK 同生态 |
| 前端 | React + TypeScript | react-force-graph-2d、react-markdown、SSE |
| 向量数据库 | ChromaDB（本地） | 轻量、Python 原生 |
| 关系数据库 | SQLite | DAG Store + 元数据，零运维 |
| 文档解析 | Docling | 16 种输入格式，结构感知分块 |

## License

MIT

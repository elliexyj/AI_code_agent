# 多智能体代码生成系统 (Multi-Agent Code Generation System)

一个基于 LLM 的自动化代码生成系统,通过多个专业智能体协作完成完整项目开发。

## 🎯 核心功能

### 智能体架构
- **ProjectPlanningAgent** (qwen3-235b) - 使用 LLM 进行项目规划与任务分解，只有在 LLM 输出无法解析为 JSON 时才回退到通用 Web 项目结构
- **CodeGenerationAgent** (qwen3-coder-flash) - 根据 planner 产出的文件描述和项目规范生成代码，采用宽松的代码提取策略避免误删 LLM 输出内容
- **CodeEvaluationAgent** (qwen3-235b) - 代码质量评估与跨文件一致性检查
- **Orchestrator** - 多智能体协调与状态管理

### 工具集成
- **WebSearchTool** (Brave Search API) - 实时搜索示例、文档和最佳实践
- **CodeExecutionTool** - 增强版代码验证工具,支持:
  - Python/JavaScript/C++/Java/C 代码执行
  - HTML/CSS/JSON 语法验证
  - **跨文件一致性检查** (HTML ↔ JS 元素ID匹配)
  - **JSON 结构验证** (数据 schema 与访问模式匹配)
- **FileSystemTool** - 文件创建、读取、版本管理

### 核心特性
1. **自动项目规划** - 根据需求生成详细任务列表
2. **智能代码生成** - 支持多种编程语言和文件类型
3. **持续质量改进** - 自动修复直到达到目标分数(0.7)
4. **Web文件验证** - 自动检测 HTML/JS/CSS/JSON 问题
5. **版本追踪** - 保留最佳版本,支持修复历史

## 🚀 快速开始

### 环境配置

1. 安装依赖:
```bash
pip install -r requirements.txt
```

2. 配置 API 密钥 (创建 `agents/.env`):
```
DASHSCOPE_API_KEY=your_qwen_api_key_here
BRAVE_API_KEY=your_brave_search_key_here
```

### 运行测试

**arXiv CS Daily 网页生成测试:**
```bash
echo 1 | python test_arxiv_cs_daily.py
```

生成完成后，可以启动本地服务器预览：
```bash
python -m http.server 8000
# 然后访问 http://localhost:8000/arxiv_cs_daily_output/index.html
```

**Web 文件验证测试:**
```bash
python test_web_validation.py
```

## 📁 项目结构

```
my_code_agent/
├── agents/                      # 智能体实现
│   ├── planner.py              # 项目规划智能体
│   ├── codegen.py              # 代码生成智能体
│   ├── evaluator.py            # 代码评估智能体
│   ├── llm_client.py           # LLM 客户端封装
│   └── .env                    # API 密钥配置
├── tools/                       # 工具集
│   ├── web_search.py           # Brave Search 集成
│   ├── code_executor.py        # 增强版代码执行器
│   └── filesystem.py           # 文件系统工具
├── scheduler/                   # 任务调度
│   └── task_scheduler.py       # 任务调度器
├── orchestrator.py             # 多智能体编排器
├── test_arxiv_cs_daily.py      # arXiv 网页测试
├── test_web_validation.py      # Web 验证测试
└── README.md                   # 本文件
```

## 🔄 工作流程

### 1. 规划阶段
```
用户需求 → Orchestrator 保存原始任务
              ↓
         Planner (LLM) → 任务列表 + 文件清单
              ↓
        按依赖排序 (data → logic → style → view)
              ↓
          (可选) Web Search 搜索示例
```

### 2. 生成阶段
```
任务列表 + 原始任务描述 → CodeGen (LLM + 项目规范)
              ↓
         生成 HTML/JS/CSS/JSON (接收完整任务上下文)
              ↓
         宽松代码提取 (保留 LLM 输出)
              ↓
         文件写入磁盘 (data 文件优先)
```

### 3. 评估阶段
```
生成的文件 → Evaluator → 质量评分 (0.0-1.0)
                ↓
           Web 文件验证 (HTML/JS/CSS/JSON)
                ↓
        跨文件一致性检查 (ID 匹配)
```

### 4. 修复阶段 (如果分数 < TARGET_QUALITY_SCORE)
```
低质量文件 → CodeGen Fix (最多 MAX_FIX_ATTEMPTS 次)
                ↓
          每次修复后重新评估
                ↓
        保留最佳版本 (分数最高)
                ↓
        达到目标或用尽尝试次数
```

## ✨ 新增功能 (v2.0 → v3.0)

### v3.0 核心改进 (2025-12-09)

**1. 文件依赖顺序生成**
- ✅ 智能排序：data (0) → logic (1) → style (2) → view (3)
- ✅ 确保数据文件先生成，视图文件最后加载
- ✅ 避免 JS 加载不存在的 JSON 导致运行时错误

**2. 统一质量控制常量**
- ✅ `TARGET_QUALITY_SCORE = 0.7` 类级别常量
- ✅ `MAX_FIX_ATTEMPTS = 5` 最大修复次数
- ✅ 所有判断逻辑使用统一常量，消除硬编码 0.7/0.6 不一致

**3. 原始任务上下文传递**
- ✅ Orchestrator 启动时保存 `original_user_task` 到内存
- ✅ 代码生成时增强 context 传递完整任务描述
- ✅ CodeGen prompt 明确显示原始任务，避免生成通用示例

**代码质量提升实测数据：**
```
v2.0: categories.json 0.58 → v3.0: 0.85 (1次修复)
v2.0: papers.json 0.15 → v3.0: 0.71 (1次修复)
v2.0: style.css 0.82 → v3.0: 0.87 (首次生成)
```

### Web 文件验证系统 (v2.0)

**HTML 验证** (`validate_html_file`):
- ✅ 检查基本结构 (DOCTYPE, html, head, body)
- ✅ 提取所有元素 ID
- ✅ 识别外部资源引用 (CSS, JS, 图片)
- ✅ 标签配对检查

**JavaScript 验证** (`validate_javascript_file`):
- ✅ Node.js 语法检查
- ✅ 提取使用的元素 ID
- ✅ 对比 HTML 找出缺失的 ID
- ✅ 识别外部资源引用

**跨文件一致性验证** (`validate_cross_file_consistency`):
### 质量阈值与文件生成策略
- **目标分数**: `TARGET_QUALITY_SCORE = 0.7` (Orchestrator 类常量)
- **最大修复次数**: `MAX_FIX_ATTEMPTS = 5` (Orchestrator 类常量)
- **文件生成顺序**: data (0) → logic (1) → style (2) → view (3) → entry_point (4)
- **原始任务保留**: 启动时保存到 `memory['original_user_task']`，每次代码生成传递
- **JSON 数据约定**: 优先生成顶层数组结构或包含顶层 `papers`/`items` 数组的对象
- **评估维度**: 
  - structure (结构) - JSON 语法、文件组织
  - readability (可读性) - 命名、注释、格式
  - functional_completeness (功能完整性) - 功能实现程度
  - requirements_adherence (需求遵从性) - 与原始任务相关性
  - cross_file_consistency (跨文件一致性) - HTML/JS/JSON 接口匹配
| v3.0 | 5次 (可配置) | 0.7 (类常量) | ✅ | ✅ 原始任务 |

## 🛠️ 配置说明

### LLM 模型
- **Planner**: qwen3-235b-a22b-thinking-2507 (需要强推理能力)
- **CodeGen**: qwen3-coder-flash (代码生成优化)
- **Evaluator**: qwen3-235b-a22b-thinking-2507 (质量评估)

### 质量阈值
- **目标分数**: 0.7 (可在 orchestrator.py 中修改)
- **最大修复次数**: 5 (可在 orchestrator.py 中修改)
- **JSON 数据约定**: 优先生成顶层数组结构，每项包含 id/title/description 等通用字段
- **评估维度**: 
  - structure (结构)
  - readability (可读性)
  - functional_completeness (功能完整性)
  - requirements_adherence (需求遵从性)
  - cross_file_consistency (跨文件一致性)

## 📝 使用示例

### 生成自定义项目

```python
from orchestrator import Orchestrator

# 初始化
orch = Orchestrator(output_dir='my_project')

# 定义需求
task_description = """
Create a responsive blog website with:
- Home page listing articles
- Article detail pages
- Category filtering
- Search functionality
"""

# 执行生成
orch.run(task_description)
```

### 验证现有 Web 文件

```python
from tools.code_executor import CodeExecutionTool

executor = CodeExecutionTool()

# 跨文件验证
result = executor.validate_cross_file_consistency(
    html_file='index.html',
    js_file='main.js',
    json_file='data.json'
)

print(f"一致性: {result['consistent']}")
print(f"问题: {result['issues']}")
## 🐛 已知问题与改进方向

### 已解决 (v3.0)
1. ✅ **文件生成顺序混乱** - HTML 在 JSON 之前生成导致路径错误
   - 解决方案: 实现 `_sort_files_by_dependency()` 按 role 排序
   
2. ✅ **质量阈值不一致** - 硬编码 0.7/0.64 导致混乱
   - 解决方案: 统一使用 `TARGET_QUALITY_SCORE` 类常量
   
3. ✅ **生成通用示例代码** - 缺少任务上下文
   - 解决方案: 保存并传递 `original_user_task` 到代码生成 prompt

### 待改进
1. **跨文件接口不一致** - papers.json 字段与 main.js 不匹配
   - 当前: 评估器只检查单文件质量
   - 建议: 在 planner 生成 `project_specification` 明确接口契约
   
2. **LLM 工具调用导致空输出** - paper.js 修复时触发工具调用返回空内容
   - 当前: 有检测但恢复机制不完善
   - 建议: 禁止修复阶段使用工具调用或更智能的重试
   
3. **评估器缺少任务相关性检查** - 未验证代码是否解决原始任务
   - 当前: 只评估代码质量，不检查 arxiv 关键词
   - 建议: 传递 task_description 到评估器，检查领域关键词
3. **修复陷入循环** - 某些问题难以在5次内解决
   - 建议: 调整评估标准或增加修复次数

## 📚 参考资料

- [Qwen API 文档](https://help.aliyun.com/zh/dashscope/)
- [Brave Search API](https://brave.com/search/api/)
- [MCP Code Executor](https://github.com/bazinga012/mcp_code_executor)

## 📄 许可证

MIT License

## 🤝 贡献

欢迎提交 Issue 和 Pull Request!

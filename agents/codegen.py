import asyncio
import json
import re
from llm_client import LLMClient

CODEGEN_SYSTEM_PROMPT = """You are CodeGenerationAgent. You can use web_search tool to search for templates, examples, or documentation when needed.

CRITICAL INSTRUCTIONS:
- Return ONLY the raw code content - no explanations, no markdown formatting, no XML tags
- Do not include code blocks like ```python or ```
- Do not add comments about the code generation process
- Generate complete, runnable code files
- If you need to use web_search tool, the system will handle it automatically
- NEVER return tool call instructions like <function=web_search> in your response
- After tool results are provided, generate code directly using those results

Example of correct output:
def hello_world():
    print("Hello, World!")

hello_world()

NOT:
```python
def hello_world():
    print("Hello, World!")

hello_world()
```

NOT:
Here's the code you requested:
def hello_world():
    print("Hello, World!")

hello_world()"""

class CodeGenerationAgent:
    def __init__(self, fs_tool=None, code_executor=None, model="qwen3-coder-flash", api_key=None):
        self.llm = LLMClient(model, api_key)
        self.fs = fs_tool
        self.code_executor = code_executor
        self.tools = {}

    def generate(self, file_info: dict, context: dict = None):
        """同步生成代码方法，支持qwen3自动判断是否调用工具"""
        return asyncio.run(self._generate_with_tools(file_info, context))

    async def _generate_with_tools(self, f, ctx):
        """使用工具调用功能的代码生成方法"""
        # 存储当前文件信息用于 fallback
        self.current_file_path = f.get('path', '')
        self.current_description = f.get('description', '')
        
        # 定义可用的工具
        tools = [
            {
                "type": "function",
                "function": {
                    "name": "web_search",
                    "description": "搜索模板、示例或文档，当需要了解特定技术、框架或最佳实践时使用",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "query": {
                                "type": "string",
                                "description": "搜索查询关键词"
                            }
                        },
                        "required": ["query"]
                    }
                }
            }
        ]

        # 构建初始消息
        file_path = f.get('path', '')
        file_role = f.get('role', 'general')
        file_desc = f.get('description', '')
        
        # 提取项目规范
        project_spec = ctx.get('project_specification', {}) if ctx else {}
        
        # 构建project specification信息
        spec_info = ""
        if project_spec:
            spec_info = "\n\nPROJECT SPECIFICATION (MUST FOLLOW):\n"
            
            # 数据模式
            if 'data_schemas' in project_spec:
                spec_info += "\nData Schemas:\n"
                for schema_name, schema_def in project_spec['data_schemas'].items():
                    spec_info += f"  {schema_name}:\n"
                    spec_info += f"    File: {schema_def.get('file_path')}\n"
                    spec_info += f"    Structure: {json.dumps(schema_def.get('structure'), indent=6)}\n"
                    if 'example' in schema_def:
                        spec_info += f"    Example: {json.dumps(schema_def.get('example'), indent=6)}\n"
            
            # 接口约定
            if 'interface_contracts' in project_spec:
                spec_info += "\nInterface Contracts (CRITICAL):\n"
                for contract_name, contract_desc in project_spec['interface_contracts'].items():
                    spec_info += f"  - {contract_name}: {contract_desc}\n"
            
            # 命名规范
            if 'naming_conventions' in project_spec:
                spec_info += "\nNaming Conventions:\n"
                for convention_type, convention_desc in project_spec['naming_conventions'].items():
                    spec_info += f"  - {convention_type}: {convention_desc}\n"
        
        # 根据文件类型提供更具体的指导
        file_type_hint = ""
        if file_path.endswith('.html'):
            file_type_hint = "Generate complete HTML5 document with proper DOCTYPE, head section (meta tags, title, CSS links), body with semantic tags, and script tags at the end. Ensure all referenced files (CSS/JS) use correct paths."
        elif file_path.endswith('.js'):
            file_type_hint = "Generate complete JavaScript with modern ES6+ syntax. Include proper DOM ready checks, error handling, and clear function names. If loading data, support both flat arrays and nested objects."
        elif file_path.endswith('.css'):
            file_type_hint = "Generate comprehensive CSS with reset rules, modern layout (flexbox/grid), responsive design, and clear organization with comments for sections."
        elif file_path.endswith('.json'):
            file_type_hint = (
                "Generate valid JSON data. For list-like data, prefer a top-level array of items, "
                "where each item is an object with fields like 'id', 'title', 'description', and optional "
                "'category', 'authors', 'time', 'link'. Only wrap the array in an extra object when the "
                "task explicitly requires that structure."
            )
        
        # 提取原始用户任务
        original_task = ctx.get('task_description', '') if ctx else ''
        
        q = f"""
ORIGINAL USER TASK:
{original_task}

FILE TO GENERATE: {file_path}
FILE ROLE: {file_role}
DESCRIPTION: {file_desc}
{spec_info}

GENERATION GUIDELINES:
{file_type_hint}

CRITICAL: Generate code that DIRECTLY SOLVES the user's task above.
Do NOT generate generic examples or tutorials.
The code must be production-ready and specific to the task requirements.
Output ONLY the raw code content without explanations or markdown formatting.
"""
        
        messages = [
            {"role": "system", "content": CODEGEN_SYSTEM_PROMPT},
            {"role": "user", "content": q}
        ]

        # 第一次调用LLM
        assistant_output = await self.llm.chat(messages, tools=tools)
        messages.append(assistant_output)

        # 处理工具调用
        if "tool_calls" in assistant_output and assistant_output["tool_calls"]:
            # 必须为每个tool_call添加对应的tool response
            for tool_call in assistant_output["tool_calls"]:
                func_name = tool_call["function"]["name"]
                
                try:
                    arguments = json.loads(tool_call["function"]["arguments"])
                    
                    if func_name == "web_search" and "web_search" in self.tools:
                        # 执行web搜索
                        search_result = self.tools["web_search"].search(arguments["query"])
                        result_content = str(search_result)
                    else:
                        # 未知工具，返回空结果
                        result_content = "Tool not available"
                    
                    # 添加工具结果到消息
                    tool_message = {
                        "role": "tool",
                        "content": result_content,
                        "tool_call_id": tool_call.get("id")
                    }
                    messages.append(tool_message)
                except Exception as e:
                    # 工具调用失败，添加错误消息
                    print(f"[CodeGen] Tool call failed: {e}")
                    tool_message = {
                        "role": "tool",
                        "content": f"Error: {str(e)}",
                        "tool_call_id": tool_call.get("id")
                    }
                    messages.append(tool_message)
            
            # 再次调用LLM获取最终结果
            final_output = await self.llm.chat(messages, tools=tools)
            
            # 检查是否还有工具调用，如果有则提示LLM生成代码
            if "tool_calls" in final_output and final_output["tool_calls"]:
                # 明确告诉LLM：不要再调用工具，直接生成代码
                print("[CodeGen] Warning: Multiple tool calls detected, requesting direct code generation")
                messages.append(final_output)
                
                # 必须为所有tool_call添加response，否则API会报错
                for tool_call in final_output["tool_calls"]:
                    messages.append({
                        "role": "tool",
                        "content": "Tool call limit reached. Please generate code directly without further tool calls.",
                        "tool_call_id": tool_call.get("id")
                    })
                
                messages.append({
                    "role": "user",
                    "content": "Please generate the complete code file now. Do not call any more tools. Output the code directly."
                })
                code_output = await self.llm.chat(messages)
                return self._extract_pure_code(code_output.get("content", ""))
            else:
                # 没有更多工具调用，提取最终代码
                return self._extract_pure_code(final_output.get("content", ""))
        else:
            # 无需工具调用，直接返回结果
            generated_code = self._extract_pure_code(assistant_output.get("content", ""))
            
            # 如果提供了fs_tool和code_executor，进行代码验证
            if self.fs and self.code_executor and f.get('path', '').endswith('.py'):
                generated_code = self._validate_generated_code(generated_code, f.get('path', ''))
            
            return generated_code
    
    def _extract_pure_code(self, content: str) -> str:
        """从LLM响应中提取纯代码内容，尽量少做破坏性处理"""
        if not content:
            return ""

        # 仅移除代码块标记
        content = re.sub(r'```[a-zA-Z]*\n?', '', content)
        content = re.sub(r'```\n?', '', content)

        lines = content.split('\n')

        # 跳过开头明显的解释性前缀
        skip_phrases = [
            'here is', 'here are', "here's",
            'the code', 'the following', 'below is',
            "i've generated", 'i have generated',
            'you can use', 'this code', 'code for'
        ]

        start = 0
        for i, line in enumerate(lines[:5]):
            line_lower = line.lower().strip()
            if any(p in line_lower for p in skip_phrases):
                start = i + 1
            else:
                # 一旦遇到不像解释的行，就认为后面都是代码
                break

        result = '\n'.join(lines[start:]).strip()
        return result if result else content.strip()
    
    def _validate_content_language(self, content: str, file_path: str) -> bool:
        """验证内容语言是否与文件扩展名匹配"""
        file_path_lower = file_path.lower()
        content_lower = content.lower().strip()
        
        # 如果内容太短,不做判断(可能是空文件或最小化代码)
        if len(content.strip()) < 20:
            return True
        
        # JavaScript 文件检查
        if file_path_lower.endswith('.js'):
            # 明确的 Python 代码特征才拒绝
            python_indicators = ['def ', 'import sys', 'import os', '__init__', 'if __name__']
            if any(indicator in content for indicator in python_indicators):
                return False
            # 其他情况放行(包括注释、简单代码等)
            return True
                
        # HTML 文件检查 - 只要有基本HTML标签就接受
        elif file_path_lower.endswith('.html'):
            # 只要包含任何 HTML 标签就认为有效
            html_indicators = ['<html', '<head', '<body', '<div', '<section', '<article', '<nav', '<header', '<footer', '<!doctype']
            if any(indicator in content_lower for indicator in html_indicators):
                return True
            # 如果完全没有 HTML 标签,才认为不匹配
            return '<' in content and '>' in content
                
        # CSS 文件检查 - 放宽条件
        elif file_path_lower.endswith('.css'):
            # 只检查是否有明显的其他语言特征
            if 'def ' in content or '__init__' in content or 'import ' in content:
                return False
            return True
        
        # JSON 文件 - 尝试解析
        elif file_path_lower.endswith('.json'):
            try:
                import json
                json.loads(content)
                return True
            except:
                return False
        
        # 其他文件类型默认接受
        return True
    
    def _generate_fallback_code(self, file_path: str, description: str = "") -> str:
        """生成通用的基础代码框架（不包含任何特定业务逻辑）"""
        file_path_lower = file_path.lower()
        desc_lower = description.lower()
        
        # JavaScript 文件
        if file_path_lower.endswith('.js'):
            # 根据文件名推断基本结构
            if 'navigation' in file_path_lower or 'nav' in file_path_lower:
                return '''// Navigation module
document.addEventListener('DOMContentLoaded', function() {
    initNavigation();
});

function initNavigation() {
    const navButtons = document.querySelectorAll('.nav-btn, .nav-link');
    
    navButtons.forEach(button => {
        button.addEventListener('click', function(e) {
            handleNavigation(e, this);
        });
    });
}

function handleNavigation(event, element) {
    // Remove active class from all nav items
    document.querySelectorAll('.nav-btn, .nav-link').forEach(item => {
        item.classList.remove('active');
    });
    
    // Add active class to clicked item
    element.classList.add('active');
    
    // Implement your navigation logic here
    console.log('Navigation clicked:', element.dataset);
}'''
            
            elif 'list' in file_path_lower or 'display' in file_path_lower:
                return '''// List display module
document.addEventListener('DOMContentLoaded', function() {
    loadAndDisplayItems();
});

function loadAndDisplayItems() {
    // Fetch data from JSON file
    const dataUrl = 'data/sample_data.json';
    
    fetch(dataUrl)
        .then(response => response.json())
        .then(data => {
            displayItems(data);
        })
        .catch(error => {
            console.error('Error loading data:', error);
            displayError('Failed to load content');
        });
}

function displayItems(data) {
    const container = document.getElementById('items-container') || document.querySelector('.items-list');
    
    if (!container) {
        console.error('Container element not found');
        return;
    }
    
    container.innerHTML = '';
    
    // Support both flat array and nested object structure
    const items = Array.isArray(data) ? data : (data.items || data.papers || data.data || []);
    
    items.forEach(item => {
        const element = createItemElement(item);
        container.appendChild(element);
    });
}

function createItemElement(item) {
    const div = document.createElement('div');
    div.className = 'item';
    div.innerHTML = `
        <h3>${item.title || 'Untitled'}</h3>
        <p>${item.description || ''}</p>
    `;
    return div;
}

function displayError(message) {
    const container = document.getElementById('items-container') || document.querySelector('.items-list');
    if (container) {
        container.innerHTML = `<p class="error">${message}</p>`;
    }
}'''
            
            elif 'detail' in file_path_lower or 'page' in file_path_lower:
                return '''// Detail page module
document.addEventListener('DOMContentLoaded', function() {
    loadDetailContent();
});

function loadDetailContent() {
    // Get ID from URL parameters
    const urlParams = new URLSearchParams(window.location.search);
    const itemId = urlParams.get('id');
    
    if (!itemId) {
        displayError('No item ID specified');
        return;
    }
    
    // Load data
    fetch('data/sample_data.json')
        .then(response => response.json())
        .then(data => {
            // Support both flat array and nested object structure
            const items = Array.isArray(data) ? data : (data.items || data.papers || data.data || []);
            const item = items.find(d => d.id === itemId);
            if (item) {
                displayDetail(item);
            } else {
                displayError('Item not found');
            }
        })
        .catch(error => {
            console.error('Error loading detail:', error);
            displayError('Failed to load content');
        });
}

function displayDetail(item) {
    // Update page content with item details
    const titleElement = document.getElementById('item-title') || document.querySelector('h1');
    const contentElement = document.getElementById('item-content') || document.querySelector('main');
    
    if (titleElement) titleElement.textContent = item.title || 'Untitled';
    if (contentElement && item.description) {
        contentElement.innerHTML = `<p>${item.description}</p>`;
    }
}

function displayError(message) {
    const container = document.querySelector('main') || document.body;
    container.innerHTML = `<p class="error">${message}</p>`;
}'''
            
            elif 'util' in file_path_lower or 'helper' in file_path_lower:
                return '''// Utility functions
function formatDate(dateString) {
    const date = new Date(dateString);
    return date.toLocaleDateString('en-US', {
        year: 'numeric',
        month: 'long',
        day: 'numeric'
    });
}

function createElement(tag, options = {}) {
    const element = document.createElement(tag);
    
    if (options.className) element.className = options.className;
    if (options.id) element.id = options.id;
    if (options.text) element.textContent = options.text;
    if (options.html) element.innerHTML = options.html;
    
    return element;
}

function fetchData(url) {
    return fetch(url)
        .then(response => {
            if (!response.ok) throw new Error('Network response was not ok');
            return response.json();
        });
}

function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}'''
            
            else:
                # 通用 JavaScript 模板
                return '''// JavaScript module
document.addEventListener('DOMContentLoaded', function() {
    init();
});

function init() {
    console.log('Module initialized');
    // Add your initialization code here
}

// Add your functions here
'''
        
        # HTML 文件
        elif file_path_lower.endswith('.html'):
            if 'index' in file_path_lower:
                return '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Home Page</title>
    <link rel="stylesheet" href="css/style.css">
    <link rel="stylesheet" href="css/responsive.css">
</head>
<body>
    <header>
        <nav>
            <h1>Website Title</h1>
            <ul class="nav-links">
                <li><a href="index.html" class="active">Home</a></li>
                <li><a href="#about">About</a></li>
                <li><a href="#contact">Contact</a></li>
            </ul>
        </nav>
    </header>
    
    <main>
        <section class="hero">
            <h2>Welcome</h2>
            <p>Main content goes here</p>
        </section>
        
        <section id="items-container">
            <!-- Dynamic content will be loaded here -->
        </section>
    </main>
    
    <footer>
        <p>&copy; 2024 Website. All rights reserved.</p>
    </footer>
    
    <script src="js/main.js"></script>
</body>
</html>'''
            
            elif 'detail' in file_path_lower:
                return '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Detail Page</title>
    <link rel="stylesheet" href="css/style.css">
    <link rel="stylesheet" href="css/responsive.css">
</head>
<body>
    <header>
        <nav>
            <a href="index.html">← Back to Home</a>
        </nav>
    </header>
    
    <main>
        <article>
            <h1 id="item-title">Item Title</h1>
            <div id="item-content">
                <p>Content will be loaded dynamically</p>
            </div>
        </article>
    </main>
    
    <footer>
        <p>&copy; 2024 Website. All rights reserved.</p>
    </footer>
    
    <script src="js/detail-page.js"></script>
</body>
</html>'''
            
            else:
                return '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Page Title</title>
    <link rel="stylesheet" href="css/style.css">
</head>
<body>
    <header>
        <h1>Page Header</h1>
    </header>
    
    <main>
        <h2>Content</h2>
        <p>Your content goes here</p>
    </main>
    
    <footer>
        <p>&copy; 2024 Website. All rights reserved.</p>
    </footer>
</body>
</html>'''
        
        # JSON 文件
        elif file_path_lower.endswith('.json'):
            if 'categor' in file_path_lower:
                return '''[
    {"id": "cat1", "name": "Category 1"},
    {"id": "cat2", "name": "Category 2"},
    {"id": "cat3", "name": "Category 3"}
]'''
            else:
                return '''[
    {
        "id": "1",
        "title": "Sample Item 1",
        "description": "Description for item 1"
    },
    {
        "id": "2",
        "title": "Sample Item 2",
        "description": "Description for item 2"
    }
]'''
        
        # CSS 文件
        elif file_path_lower.endswith('.css'):
            return '''/* Stylesheet */
* {
    margin: 0;
    padding: 0;
    box-sizing: border-box;
}

body {
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, sans-serif;
    line-height: 1.6;
    color: #333;
}

header {
    background: #333;
    color: #fff;
    padding: 1rem 2rem;
}

main {
    padding: 2rem;
    max-width: 1200px;
    margin: 0 auto;
}

footer {
    background: #f4f4f4;
    padding: 1rem 2rem;
    text-align: center;
    margin-top: 2rem;
}

/* Add your custom styles here */
'''
        
        # Python 文件
        elif file_path_lower.endswith('.py'):
            return '''# Python module

def main():
    """Main function"""
    print("Module initialized")
    pass

if __name__ == "__main__":
    main()
'''
        
        # 其他文件类型
        else:
            return f'# File: {file_path}\n# Add your content here\n'
    
    def _validate_generated_code(self, code: str, file_path: str) -> str:
        """验证生成的代码，确保其可执行性"""
        if not code or not self.fs or not self.code_executor:
            return code
        
        # 创建临时文件进行验证
        temp_file = "temp_validation.py"
        try:
            # 写入临时文件
            self.fs.write_file(temp_file, code)
            
            # 执行代码验证
            execution_result = self.code_executor.run_python_file(temp_file)
            
            # 如果执行失败，尝试修复语法错误
            if execution_result.get("returncode", -1) != 0:
                # 这里可以添加自动修复逻辑，目前先记录错误
                print(f"代码验证失败: {execution_result.get('stderr', 'Unknown error')}")
                # 可以在这里调用LLM进行自动修复
                # fixed_code = self._fix_code_syntax(code, execution_result.get('stderr', ''))
                # return fixed_code if fixed_code else code
            
        except Exception as e:
            print(f"代码验证过程中出错: {str(e)}")
        
        return code
    
    def fix(self, old_content: str, review: dict):
        """同步修复代码方法，支持工具调用"""
        return asyncio.run(self._fix_with_tools(old_content, review))

    async def _fix_with_tools(self, old, review):
        """使用工具调用功能的代码修复方法"""
        tools = [
            {
                "type": "function",
                "function": {
                    "name": "web_search",
                    "description": "搜索错误修复方法、最佳实践或相关文档",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "query": {
                                "type": "string", 
                                "description": "搜索查询关键词，如错误信息、技术问题等"
                            }
                        },
                        "required": ["query"]
                    }
                }
            }
        ]

        # 从review中提取问题描述
        notes = review.get('notes', '')
        if not notes and 'evaluation' in review:
            # 如果没有notes，从evaluation字段生成问题描述
            eval_info = review['evaluation']
            issues = []
            for key, value in eval_info.items():
                if isinstance(value, str) and ('issue' in value.lower() or 'problem' in value.lower() or 'error' in value.lower()):
                    issues.append(f"{key}: {value}")
            notes = "; ".join(issues) if issues else "Quality improvement needed"
        
        print(f"[CodeGen] Fix request - Issues to address: {notes[:200]}...")
        print(f"[CodeGen] Original content length: {len(old)} bytes")
        
        prompt = f"""修复以下代码：
        问题：{notes}
        原始代码：{old}
        
        如果需要搜索错误解决方案或最佳实践，可以使用web_search工具。"""
        
        messages = [
            {"role": "system", "content": CODEGEN_SYSTEM_PROMPT},
            {"role": "user", "content": prompt}
        ]

        assistant_output = await self.llm.chat(messages, tools=tools)
        messages.append(assistant_output)
        
        print(f"[CodeGen] LLM response content length: {len(str(assistant_output.get('content', '')))}")

        # 处理工具调用
        if "tool_calls" in assistant_output and assistant_output["tool_calls"]:
            print(f"[CodeGen] Processing {len(assistant_output['tool_calls'])} tool calls in fix")
            for tool_call in assistant_output["tool_calls"]:
                func_name = tool_call["function"]["name"]
                arguments = json.loads(tool_call["function"]["arguments"])
                
                if func_name == "web_search" and "web_search" in self.tools:
                    search_result = self.tools["web_search"].search(arguments["query"])
                    
                    tool_message = {
                        "role": "tool",
                        "content": str(search_result),
                        "tool_call_id": tool_call.get("id")
                    }
                    messages.append(tool_message)
            
            final_output = await self.llm.chat(messages, tools=tools)
            print(f"[CodeGen] Final output after tool calls, content length: {len(str(final_output.get('content', '')))}")
            extracted = self._extract_pure_code(final_output.get("content", ""))
            print(f"[CodeGen] Extracted code length: {len(extracted)} bytes")
            return extracted
        else:
            print(f"[CodeGen] No tool calls, extracting code directly")
            extracted = self._extract_pure_code(assistant_output.get("content", ""))
            print(f"[CodeGen] Extracted code length: {len(extracted)} bytes")
            return extracted

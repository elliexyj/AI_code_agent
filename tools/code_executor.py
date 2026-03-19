import subprocess
import sys
import os
import tempfile
import json
import threading
import time
import uuid
import re
from typing import Dict, List, Optional, Any, Set
from pathlib import Path
import logging

# MCP工具描述定义
CODE_EXECUTION_TOOLS = {
    "execute_code": {
        "name": "execute_code",
        "description": "Execute code in a specified programming language. Best for short code snippets.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "code": {
                    "type": "string",
                    "description": "The code to execute"
                },
                "language": {
                    "type": "string",
                    "description": "Programming language",
                    "enum": ["python", "javascript", "java", "cpp", "c"],
                    "default": "python"
                },
                "filename": {
                    "type": "string",
                    "description": "Optional filename for the code file"
                }
            },
            "required": ["code"]
        }
    },
    "install_dependencies": {
        "name": "install_dependencies",
        "description": "Install Python packages in the environment.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "packages": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of package names to install"
                }
            },
            "required": ["packages"]
        }
    },
    "run_command": {
        "name": "run_command",
        "description": "Execute a system command with optional stdin input.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": "The command to execute"
                },
                "stdin": {
                    "type": "string",
                    "description": "Optional stdin input"
                },
                "working_directory": {
                    "type": "string",
                    "description": "Working directory for command execution"
                }
            },
            "required": ["command"]
        }
    }
}

class CodeExecutionTool:
    """
    代码执行工具，支持多种编程语言和执行模式
    基于MCP Code Executor的最佳实践设计
    """
    
    @classmethod
    def get_tool_descriptions(cls) -> Dict[str, Dict]:
        """获取所有工具的MCP描述"""
        return CODE_EXECUTION_TOOLS
    """
    代码执行工具，支持多种编程语言和执行模式
    """
    
    def __init__(self, timeout=10, max_output_size=1024*1024):  # 1MB max output
        """
        初始化代码执行工具
        
        Args:
            timeout: 执行超时时间（秒）
            max_output_size: 最大输出大小（字节）
        """
        self.timeout = timeout
        self.max_output_size = max_output_size
        self.temp_dir = tempfile.mkdtemp()
        
        # 支持的语言及其执行命令
        self.language_configs = {
            '.py': {
                'command': [sys.executable],
                'name': 'Python',
                'compile': False
            },
            '.js': {
                'command': ['node'],
                'name': 'JavaScript',
                'compile': False
            },
            '.java': {
                'command': ['java'],
                'name': 'Java',
                'compile': True,
                'compile_command': ['javac']
            },
            '.cpp': {
                'command': ['./a.out'] if os.name != 'nt' else ['a.exe'],
                'name': 'C++',
                'compile': True,
                'compile_command': ['g++', '-o', 'a.out'] if os.name != 'nt' else ['g++', '-o', 'a.exe']
            },
            '.c': {
                'command': ['./a.out'] if os.name != 'nt' else ['a.exe'],
                'name': 'C',
                'compile': True,
                'compile_command': ['gcc', '-o', 'a.out'] if os.name != 'nt' else ['gcc', '-o', 'a.exe']
            }
        }
        
        # 执行历史
        self.execution_history = []
        
        # 代码文件管理
        self.code_files = {}  # 管理创建的代码文件
        
    def execute_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """
        MCP标准工具执行接口
        
        Args:
            tool_name: 工具名称
            arguments: 工具参数
            
        Returns:
            MCP标准响应格式
        """
        try:
            if tool_name == "execute_code":
                return self._execute_code_tool(arguments)
            elif tool_name == "install_dependencies":
                return self._install_dependencies_tool(arguments)
            elif tool_name == "run_command":
                return self._run_command_tool(arguments)
            else:
                return {
                    "content": [{"type": "text", "text": f"Unknown tool: {tool_name}"}],
                    "isError": True
                }
        except Exception as e:
            logging.error(f"Tool execution error: {str(e)}")
            return {
                "content": [{"type": "text", "text": f"Tool execution failed: {str(e)}"}],
                "isError": True
            }
    
    def _execute_code_tool(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """执行代码工具实现"""
        code = arguments.get("code")
        language = arguments.get("language", "python")
        filename = arguments.get("filename")
        
        if not code:
            return {
                "content": [{"type": "text", "text": "Error: Code parameter is required"}],
                "isError": True
            }
        
        result = self.run_code_string(code, language, filename)
        
        # 格式化输出
        output_text = f"**Code Execution Result ({result['language']})**\n\n"
        
        if result['returncode'] == 0:
            output_text += f"**Status:** Success\n"
            if result['stdout']:
                output_text += f"**Output:**\n```\n{result['stdout']}\n```\n"
        else:
            output_text += f"**Status:** Failed (exit code: {result['returncode']})\n"
            if result['stderr']:
                output_text += f"**Error:**\n```\n{result['stderr']}\n```\n"
        
        output_text += f"**Execution Time:** {result['execution_time']:.3f} seconds"
        
        return {
            "content": [{"type": "text", "text": output_text}],
            "isError": result['returncode'] != 0
        }
    
    def _install_dependencies_tool(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """安装依赖包工具实现"""
        packages = arguments.get("packages", [])
        
        if not packages:
            return {
                "content": [{"type": "text", "text": "Error: Packages list is required"}],
                "isError": True
            }
        
        results = []
        for package in packages:
            try:
                cmd = [sys.executable, "-m", "pip", "install", package]
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
                
                if result.returncode == 0:
                    results.append(f"✅ {package}: Installed successfully")
                else:
                    results.append(f"❌ {package}: Installation failed - {result.stderr}")
            except Exception as e:
                results.append(f"❌ {package}: Error - {str(e)}")
        
        output_text = "**Package Installation Results:**\n\n" + "\n".join(results)
        
        return {
            "content": [{"type": "text", "text": output_text}],
            "isError": False
        }
    
    def _run_command_tool(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """执行系统命令工具实现"""
        command = arguments.get("command")
        stdin_input = arguments.get("stdin")
        working_dir = arguments.get("working_directory", os.getcwd())
        
        if not command:
            return {
                "content": [{"type": "text", "text": "Error: Command parameter is required"}],
                "isError": True
            }
        
        try:
            # 分解命令
            if isinstance(command, str):
                import shlex
                cmd_parts = shlex.split(command)
            else:
                cmd_parts = command
            
            # 执行命令
            proc = subprocess.run(
                cmd_parts,
                input=stdin_input,
                capture_output=True,
                text=True,
                timeout=self.timeout,
                cwd=working_dir
            )
            
            # 格式化输出
            output_text = f"**Command Execution Result**\n\n"
            output_text += f"**Command:** `{' '.join(cmd_parts)}`\n"
            output_text += f"**Working Directory:** `{working_dir}`\n"
            output_text += f"**Exit Code:** {proc.returncode}\n\n"
            
            if proc.stdout:
                output_text += f"**STDOUT:**\n```\n{proc.stdout}\n```\n\n"
            
            if proc.stderr:
                output_text += f"**STDERR:**\n```\n{proc.stderr}\n```\n"
            
            return {
                "content": [{"type": "text", "text": output_text}],
                "isError": proc.returncode != 0
            }
            
        except subprocess.TimeoutExpired:
            return {
                "content": [{"type": "text", "text": f"Command timed out after {self.timeout} seconds"}],
                "isError": True
            }
        except Exception as e:
            return {
                "content": [{"type": "text", "text": f"Command execution failed: {str(e)}"}],
                "isError": True
            }
    
    def run_python_file(self, path: str) -> Dict[str, Any]:
        """
        执行Python文件（保持向后兼容）
        
        Args:
            path: Python文件路径
            
        Returns:
            执行结果字典
        """
        return self.run_file(path)
    
    def run_file(self, path: str, args: List[str] = None, env_vars: Dict[str, str] = None) -> Dict[str, Any]:
        """
        执行指定文件
        
        Args:
            path: 文件路径
            args: 命令行参数
            env_vars: 环境变量
            
        Returns:
            执行结果字典
        """
        start_time = time.time()
        
        try:
            # 检查文件是否存在
            if not os.path.exists(path):
                return {
                    "returncode": -1,
                    "stdout": "",
                    "stderr": f"File not found: {path}",
                    "execution_time": 0,
                    "language": "unknown"
                }
            
            # 获取文件扩展名
            file_ext = Path(path).suffix.lower()
            
            if file_ext not in self.language_configs:
                return {
                    "returncode": -1,
                    "stdout": "",
                    "stderr": f"Unsupported file type: {file_ext}",
                    "execution_time": 0,
                    "language": "unknown"
                }
            
            config = self.language_configs[file_ext]
            language = config['name']
            
            # 编译步骤（如果需要）
            if config.get('compile', False):
                compile_result = self._compile_file(path, config)
                if compile_result['returncode'] != 0:
                    execution_time = time.time() - start_time
                    return {
                        "returncode": compile_result['returncode'],
                        "stdout": compile_result['stdout'],
                        "stderr": f"Compilation failed: {compile_result['stderr']}",
                        "execution_time": execution_time,
                        "language": language
                    }
            
            # 构建执行命令
            command = config['command'].copy()
            
            # 对于解释型语言，添加文件路径
            if not config.get('compile', False):
                command.append(path)
            
            # 添加命令行参数
            if args:
                command.extend(args)
            
            # 设置环境变量
            env = os.environ.copy()
            if env_vars:
                env.update(env_vars)
            
            # 执行命令
            result = self._execute_command(command, env, os.path.dirname(path))
            execution_time = time.time() - start_time
            
            # 记录执行历史
            history_entry = {
                "timestamp": time.time(),
                "file_path": path,
                "language": language,
                "command": ' '.join(command),
                "returncode": result['returncode'],
                "execution_time": execution_time,
                "success": result['returncode'] == 0
            }
            self.execution_history.append(history_entry)
            
            return {
                "returncode": result['returncode'],
                "stdout": result['stdout'],
                "stderr": result['stderr'],
                "execution_time": execution_time,
                "language": language
            }
            
        except Exception as e:
            execution_time = time.time() - start_time
            return {
                "returncode": -1,
                "stdout": "",
                "stderr": str(e),
                "execution_time": execution_time,
                "language": "unknown"
            }
    
    def _compile_file(self, path: str, config: Dict) -> Dict[str, Any]:
        """
        编译源代码文件
        
        Args:
            path: 源文件路径
            config: 语言配置
            
        Returns:
            编译结果
        """
        compile_command = config['compile_command'].copy()
        compile_command.append(path)
        
        return self._execute_command(compile_command, os.environ.copy(), os.path.dirname(path))
    
    def _execute_command(self, command: List[str], env: Dict[str, str], cwd: str) -> Dict[str, Any]:
        """
        执行系统命令
        
        Args:
            command: 命令列表
            env: 环境变量
            cwd: 工作目录
            
        Returns:
            执行结果
        """
        try:
            proc = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=self.timeout,
                env=env,
                cwd=cwd
            )
            
            # 限制输出大小
            stdout = proc.stdout
            stderr = proc.stderr
            
            if len(stdout) > self.max_output_size:
                stdout = stdout[:self.max_output_size] + "\n... (output truncated)"
            
            if len(stderr) > self.max_output_size:
                stderr = stderr[:self.max_output_size] + "\n... (output truncated)"
            
            return {
                "returncode": proc.returncode,
                "stdout": stdout,
                "stderr": stderr
            }
            
        except subprocess.TimeoutExpired:
            return {
                "returncode": -1,
                "stdout": "",
                "stderr": f"Execution timed out after {self.timeout} seconds"
            }
        except Exception as e:
            return {
                "returncode": -1,
                "stdout": "",
                "stderr": str(e)
            }
    
    def run_code_string(self, code: str, language: str = "python", filename: str = None) -> Dict[str, Any]:
        """
        执行代码字符串
        
        Args:
            code: 代码内容
            language: 编程语言
            filename: 临时文件名（可选）
            
        Returns:
            执行结果
        """
        # 语言到文件扩展名的映射
        lang_to_ext = {
            "python": ".py",
            "javascript": ".js",
            "java": ".java",
            "cpp": ".cpp",
            "c": ".c"
        }
        
        file_ext = lang_to_ext.get(language.lower(), ".py")
        
        # 创建临时文件
        if filename is None:
            filename = f"temp_code_{int(time.time())}{file_ext}"
        
        temp_file_path = os.path.join(self.temp_dir, filename)
        
        try:
            # 写入代码到临时文件
            with open(temp_file_path, 'w', encoding='utf-8') as f:
                f.write(code)
            
            # 执行文件
            result = self.run_file(temp_file_path)
            
            return result
            
        except Exception as e:
            return {
                "returncode": -1,
                "stdout": "",
                "stderr": str(e),
                "execution_time": 0,
                "language": language
            }
        finally:
            # 清理临时文件
            if os.path.exists(temp_file_path):
                try:
                    os.remove(temp_file_path)
                except:
                    pass  # 忽略删除失败
    
    def validate_syntax(self, code: str, language: str = "python") -> Dict[str, Any]:
        """
        验证代码语法
        
        Args:
            code: 代码内容
            language: 编程语言
            
        Returns:
            验证结果
        """
        if language.lower() == "python":
            try:
                compile(code, '<string>', 'exec')
                return {
                    "valid": True,
                    "error": None,
                    "language": language
                }
            except SyntaxError as e:
                return {
                    "valid": False,
                    "error": f"语法错误在第{e.lineno}行: {e.msg}",
                    "language": language,
                    "line_number": e.lineno
                }
            except Exception as e:
                return {
                    "valid": False,
                    "error": str(e),
                    "language": language
                }
        else:
            # 对于其他语言，尝试编译来验证语法
            result = self.run_code_string(code, language)
            return {
                "valid": result['returncode'] == 0,
                "error": result['stderr'] if result['returncode'] != 0 else None,
                "language": language
            }
    
    def get_execution_stats(self) -> Dict[str, Any]:
        """
        获取执行统计信息
        
        Returns:
            统计信息字典
        """
        if not self.execution_history:
            return {
                "total_executions": 0,
                "success_rate": 0,
                "avg_execution_time": 0,
                "languages_used": [],
                "most_used_language": None
            }
        
        total = len(self.execution_history)
        successful = len([h for h in self.execution_history if h['success']])
        avg_time = sum(h['execution_time'] for h in self.execution_history) / total
        
        languages = [h['language'] for h in self.execution_history]
        language_counts = {}
        for lang in languages:
            language_counts[lang] = language_counts.get(lang, 0) + 1
        
        most_used = max(language_counts, key=language_counts.get) if language_counts else None
        
        return {
            "total_executions": total,
            "success_rate": (successful / total) * 100,
            "avg_execution_time": avg_time,
            "languages_used": list(set(languages)),
            "most_used_language": most_used,
            "language_distribution": language_counts
        }
    
    def clear_history(self):
        """清除执行历史"""
        self.execution_history.clear()
    
    def set_timeout(self, timeout: int):
        """设置执行超时时间"""
        self.timeout = timeout
    
    def check_dependencies(self, language: str) -> Dict[str, Any]:
        """
        检查运行环境依赖
        
        Args:
            language: 编程语言
            
        Returns:
            依赖检查结果
        """
        results = {}
        
        if language.lower() == "python":
            try:
                result = subprocess.run([sys.executable, '--version'], 
                                      capture_output=True, text=True, timeout=5)
                results['python'] = {
                    'available': result.returncode == 0,
                    'version': result.stdout.strip() if result.returncode == 0 else 'Not found'
                }
            except:
                results['python'] = {'available': False, 'version': 'Not found'}
        
        elif language.lower() == "javascript":
            try:
                result = subprocess.run(['node', '--version'], 
                                      capture_output=True, text=True, timeout=5)
                results['node'] = {
                    'available': result.returncode == 0,
                    'version': result.stdout.strip() if result.returncode == 0 else 'Not found'
                }
            except:
                results['node'] = {'available': False, 'version': 'Not found'}
        
        elif language.lower() == "java":
            try:
                result = subprocess.run(['java', '-version'], 
                                      capture_output=True, text=True, timeout=5)
                results['java'] = {
                    'available': result.returncode == 0,
                    'version': result.stderr.split('\n')[0] if result.returncode == 0 else 'Not found'
                }
            except:
                results['java'] = {'available': False, 'version': 'Not found'}
        
        return results
    
    def initialize_code_file(self, content: str, filename: str = None) -> str:
        """
        初始化代码文件（增量代码生成的第一步）
        
        Args:
            content: 初始代码内容
            filename: 文件名（可选）
            
        Returns:
            创建的文件路径
        """
        if filename is None:
            filename = f"code_{uuid.uuid4().hex[:8]}.py"
        elif not filename.endswith('.py'):
            filename += '.py'
            
        file_path = os.path.join(self.temp_dir, filename)
        
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
        
        # 记录文件
        self.code_files[filename] = file_path
        
        return file_path
    
    def append_to_code_file(self, file_path: str, content: str) -> bool:
        """
        向现有代码文件追加内容
        
        Args:
            file_path: 文件路径
            content: 要追加的内容
            
        Returns:
            是否成功
        """
        try:
            with open(file_path, 'a', encoding='utf-8') as f:
                f.write("\n" + content)
            return True
        except Exception as e:
            logging.error(f"Failed to append to file {file_path}: {str(e)}")
            return False
    
    def read_code_file(self, file_path: str) -> str:
        """
        读取代码文件内容
        
        Args:
            file_path: 文件路径
            
        Returns:
            文件内容
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return f.read()
        except Exception as e:
            logging.error(f"Failed to read file {file_path}: {str(e)}")
            return ""
    
    def execute_code_file(self, file_path: str) -> Dict[str, Any]:
        """
        执行代码文件
        
        Args:
            file_path: 文件路径
            
        Returns:
            执行结果
        """
        return self.run_file(file_path)
    
    def get_code_files(self) -> Dict[str, str]:
        """获取所有管理的代码文件"""
        return self.code_files.copy()
    
    def check_installed_packages(self, packages: List[str]) -> Dict[str, bool]:
        """
        检查Python包是否已安装
        
        Args:
            packages: 包名列表
            
        Returns:
            包安装状态字典
        """
        results = {}
        for package in packages:
            try:
                __import__(package)
                results[package] = True
            except ImportError:
                try:
                    import importlib.util
                    spec = importlib.util.find_spec(package)
                    results[package] = spec is not None
                except:
                    results[package] = False
        
        return results
    
    def get_environment_info(self) -> Dict[str, Any]:
        """获取现在的执行环境信息"""
        return {
            "python_executable": sys.executable,
            "python_version": sys.version,
            "working_directory": os.getcwd(),
            "temp_directory": self.temp_dir,
            "timeout": self.timeout,
            "max_output_size": self.max_output_size,
            "supported_languages": list(self.language_configs.keys()),
            "managed_files": len(self.code_files)
        }
    
    def get_detailed_stats(self) -> Dict[str, Any]:
        """获取详细的统计信息"""
        basic_stats = self.get_execution_stats()
        
        # 添加更多统计信息
        recent_executions = [h for h in self.execution_history if time.time() - h['timestamp'] < 3600]  # 近一小时
        
        basic_stats.update({
            "recent_executions_count": len(recent_executions),
            "environment_info": self.get_environment_info(),
            "error_patterns": self._analyze_error_patterns()
        })
        
        return basic_stats
    
    def _analyze_error_patterns(self) -> Dict[str, int]:
        """分析常见错误模式"""
        error_patterns = {}
        
        for entry in self.execution_history:
            if not entry['success']:
                # 这里可以添加更复杂的错误分类逻辑
                language = entry.get('language', 'unknown')
                error_key = f"{language}_error"
                error_patterns[error_key] = error_patterns.get(error_key, 0) + 1
        
        return error_patterns
    
    # ==================== Web文件验证功能 ====================
    
    def validate_html_file(self, file_path: str) -> Dict[str, Any]:
        """
        验证HTML文件的基本结构和语法
        
        Returns:
            {
                "valid": bool,
                "errors": List[str],
                "warnings": List[str],
                "element_ids": Set[str],  # 提取的所有元素ID
                "external_refs": {  # 外部引用
                    "css": List[str],
                    "js": List[str],
                    "images": List[str]
                }
            }
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
        except Exception as e:
            return {"valid": False, "errors": [f"Failed to read file: {str(e)}"], "warnings": []}
        
        errors = []
        warnings = []
        element_ids = set()
        external_refs = {"css": [], "js": [], "images": []}
        
        # 基本结构检查
        if not re.search(r'<!DOCTYPE\s+html>', content, re.IGNORECASE):
            warnings.append("Missing DOCTYPE declaration")
        
        if not re.search(r'<html[^>]*>', content, re.IGNORECASE):
            errors.append("Missing <html> tag")
        
        if not re.search(r'<head[^>]*>.*</head>', content, re.IGNORECASE | re.DOTALL):
            warnings.append("Missing or empty <head> section")
        
        if not re.search(r'<body[^>]*>.*</body>', content, re.IGNORECASE | re.DOTALL):
            errors.append("Missing <body> section")
        
        # 提取所有 id 属性
        id_pattern = r'id=["\']([^"\']+)["\']'
        element_ids = set(re.findall(id_pattern, content))
        
        # 提取外部资源引用
        # CSS links
        css_pattern = r'<link[^>]+href=["\']([^"\']+\.css)["\']'
        external_refs["css"] = re.findall(css_pattern, content, re.IGNORECASE)
        
        # JS scripts
        js_pattern = r'<script[^>]+src=["\']([^"\']+\.js)["\']'
        external_refs["js"] = re.findall(js_pattern, content, re.IGNORECASE)
        
        # Images
        img_pattern = r'<img[^>]+src=["\']([^"\']+)["\']'
        external_refs["images"] = re.findall(img_pattern, content, re.IGNORECASE)
        
        # 检查标签配对（简单检查）
        open_tags = re.findall(r'<([a-zA-Z][a-zA-Z0-9]*)[^>]*>', content)
        close_tags = re.findall(r'</([a-zA-Z][a-zA-Z0-9]*)>', content)
        
        # 自闭合标签不需要配对
        self_closing = {'img', 'br', 'hr', 'input', 'meta', 'link', 'area', 'base', 'col', 'embed', 'param', 'source', 'track', 'wbr'}
        open_tags = [tag for tag in open_tags if tag.lower() not in self_closing]
        
        if len(open_tags) != len(close_tags):
            warnings.append(f"Possible tag mismatch: {len(open_tags)} opening tags, {len(close_tags)} closing tags")
        
        return {
            "valid": len(errors) == 0,
            "errors": errors,
            "warnings": warnings,
            "element_ids": element_ids,
            "external_refs": external_refs
        }
    
    def validate_javascript_file(self, file_path: str, related_html_ids: Set[str] = None) -> Dict[str, Any]:
        """
        验证JavaScript文件的语法和DOM访问
        
        Args:
            file_path: JS文件路径
            related_html_ids: 相关HTML文件中的元素ID集合
            
        Returns:
            {
                "valid": bool,
                "syntax_errors": List[str],
                "warnings": List[str],
                "used_ids": Set[str],  # JS中使用的元素ID
                "missing_ids": Set[str],  # JS中使用但HTML中不存在的ID
                "external_refs": List[str]  # 引用的外部文件
            }
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
        except Exception as e:
            return {"valid": False, "syntax_errors": [f"Failed to read file: {str(e)}"], "warnings": []}
        
        syntax_errors = []
        warnings = []
        used_ids = set()
        external_refs = []
        
        # 使用 Node.js 检查语法（如果可用）
        try:
            # 创建临时文件进行语法检查
            temp_file = os.path.join(self.temp_dir, f"syntax_check_{uuid.uuid4().hex[:8]}.js")
            with open(temp_file, 'w', encoding='utf-8') as f:
                f.write(content)
            
            result = subprocess.run(
                ['node', '--check', temp_file],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode != 0:
                syntax_errors.append(f"Syntax error: {result.stderr}")
            
            # 清理临时文件
            try:
                os.remove(temp_file)
            except:
                pass
                
        except FileNotFoundError:
            warnings.append("Node.js not available, skipping syntax check")
        except Exception as e:
            warnings.append(f"Syntax check failed: {str(e)}")
        
        # 提取使用的元素ID
        # getElementById
        id_patterns = [
            r'getElementById\(["\']([^"\']+)["\']\)',
            r'querySelector\(["\']#([^"\']+)["\']\)',
            r'querySelectorAll\(["\']#([^"\']+)["\']?\)'
        ]
        
        for pattern in id_patterns:
            found_ids = re.findall(pattern, content)
            used_ids.update(found_ids)
        
        # 提取 fetch/import 引用
        fetch_pattern = r'(?:fetch|import)\(["\']([^"\']+)["\']'
        external_refs = re.findall(fetch_pattern, content)
        
        # 检查ID是否存在于HTML中
        missing_ids = set()
        if related_html_ids is not None:
            missing_ids = used_ids - related_html_ids
        
        if missing_ids:
            warnings.append(f"IDs used in JS but not found in HTML: {', '.join(missing_ids)}")
        
        return {
            "valid": len(syntax_errors) == 0,
            "syntax_errors": syntax_errors,
            "warnings": warnings,
            "used_ids": used_ids,
            "missing_ids": missing_ids,
            "external_refs": external_refs
        }
    
    def validate_css_file(self, file_path: str) -> Dict[str, Any]:
        """
        验证CSS文件的基本语法
        
        Returns:
            {
                "valid": bool,
                "errors": List[str],
                "warnings": List[str],
                "selectors": List[str]  # CSS选择器列表
            }
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
        except Exception as e:
            return {"valid": False, "errors": [f"Failed to read file: {str(e)}"], "warnings": []}
        
        errors = []
        warnings = []
        selectors = []
        
        # 基本语法检查：括号匹配
        open_braces = content.count('{')
        close_braces = content.count('}')
        
        if open_braces != close_braces:
            errors.append(f"Brace mismatch: {open_braces} opening, {close_braces} closing")
        
        # 提取选择器
        selector_pattern = r'([^{}]+)\s*\{'
        selectors = re.findall(selector_pattern, content)
        selectors = [s.strip() for s in selectors if s.strip()]
        
        # 检查常见错误
        if re.search(r'}\s*[^}{\s]', content):
            warnings.append("Possible missing semicolon or brace")
        
        return {
            "valid": len(errors) == 0,
            "errors": errors,
            "warnings": warnings,
            "selectors": selectors
        }
    
    def validate_json_file(self, file_path: str, expected_schema: Dict = None) -> Dict[str, Any]:
        """
        验证JSON文件的语法和结构
        
        Args:
            file_path: JSON文件路径
            expected_schema: 期望的数据结构（可选）
            
        Returns:
            {
                "valid": bool,
                "errors": List[str],
                "warnings": List[str],
                "data": Dict,  # 解析后的数据
                "root_keys": List[str]  # 顶层键
            }
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
        except Exception as e:
            return {"valid": False, "errors": [f"Failed to read file: {str(e)}"], "warnings": []}
        
        errors = []
        warnings = []
        data = None
        root_keys = []
        
        # 解析JSON
        try:
            data = json.loads(content)
            
            if isinstance(data, dict):
                root_keys = list(data.keys())
            elif isinstance(data, list):
                warnings.append("JSON root is an array, not an object")
            
        except json.JSONDecodeError as e:
            errors.append(f"JSON parse error at line {e.lineno}: {e.msg}")
            return {
                "valid": False,
                "errors": errors,
                "warnings": warnings,
                "data": None,
                "root_keys": []
            }
        
        # 检查期望的schema
        if expected_schema and isinstance(data, dict):
            for key, expected_type in expected_schema.items():
                if key not in data:
                    warnings.append(f"Missing expected key: {key}")
                elif expected_type and not isinstance(data[key], expected_type):
                    warnings.append(f"Key '{key}' has unexpected type: expected {expected_type.__name__}, got {type(data[key]).__name__}")
        
        return {
            "valid": len(errors) == 0,
            "errors": errors,
            "warnings": warnings,
            "data": data,
            "root_keys": root_keys
        }
    
    def validate_cross_file_consistency(self, html_file: str, js_file: str, json_file: str = None) -> Dict[str, Any]:
        """
        验证HTML、JS和JSON文件之间的一致性
        
        Returns:
            {
                "consistent": bool,
                "issues": List[str],
                "html_ids": Set[str],
                "js_used_ids": Set[str],
                "missing_ids": Set[str],
                "json_structure": Dict
            }
        """
        issues = []
        
        # 验证HTML
        html_result = self.validate_html_file(html_file)
        if not html_result["valid"]:
            issues.extend([f"HTML: {err}" for err in html_result["errors"]])
        
        html_ids = html_result.get("element_ids", set())
        
        # 验证JS
        js_result = self.validate_javascript_file(js_file, html_ids)
        if not js_result["valid"]:
            issues.extend([f"JS: {err}" for err in js_result["syntax_errors"]])
        
        js_used_ids = js_result.get("used_ids", set())
        missing_ids = js_result.get("missing_ids", set())
        
        if missing_ids:
            issues.append(f"JS references non-existent HTML IDs: {', '.join(missing_ids)}")
        
        # 验证JSON（如果提供）
        json_structure = None
        if json_file and os.path.exists(json_file):
            json_result = self.validate_json_file(json_file)
            if not json_result["valid"]:
                issues.extend([f"JSON: {err}" for err in json_result["errors"]])
            json_structure = json_result.get("data")
            
            # 检查JS中的数据访问模式
            if json_structure and isinstance(json_structure, dict):
                # 检查JS是否正确访问JSON结构
                if 'papers' in json_structure and 'data.papers' not in open(js_file, 'r', encoding='utf-8').read():
                    issues.append("JS may not correctly access JSON structure (expected 'data.papers')")
        
        return {
            "consistent": len(issues) == 0,
            "issues": issues,
            "html_ids": html_ids,
            "js_used_ids": js_used_ids,
            "missing_ids": missing_ids,
            "json_structure": json_structure
        }
    
    def __del__(self):
        """清理临时目录"""
        try:
            import shutil
            if os.path.exists(self.temp_dir):
                shutil.rmtree(self.temp_dir)
        except:
            pass  # 忽略清理失败

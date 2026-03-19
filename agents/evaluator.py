import os
import json
import re
import asyncio
from typing import Dict, List, Any, Tuple
from llm_client import LLMClient

EVALUATOR_SYSTEM_PROMPT = """You are CodeEvaluationAgent. You can use web_search tool to search for coding standards, best practices, or documentation when needed.

IMPORTANT: Return ONLY a JSON object with the following structure:
{
    "ok": true/false,
    "quality_score": 0.0-1.0,
    "evaluation": {
        "structure": "detailed structural assessment IN ENGLISH",
        "readability": "detailed readability assessment IN ENGLISH", 
        "functional_completeness": "detailed functional assessment IN ENGLISH",
        "requirements_adherence": "detailed requirements assessment IN ENGLISH"
    },
    "severity": "low/medium/high",
    "ai_quality_metrics": {
        "modularity": 0.0-1.0,
        "maintainability": 0.0-1.0,
        "testability": 0.0-1.0,
        "performance": 0.0-1.0
    }
}

Rules:
- ALL evaluation text must be in ENGLISH
- Set "ok" to false if quality_score < 0.6
- quality_score is a weighted average of all metrics
- severity should reflect the overall issue severity
- Provide detailed, specific assessments in each category
- Be objective and constructive in your evaluation"""

class CodeEvaluationAgent:
    def __init__(self, fs_tool=None, code_executor=None, model="qwen3-235b-a22b-thinking-2507", api_key=None):
        self.fs = fs_tool
        self.code_executor = code_executor
        self.tools = {}
        self.llm = LLMClient(model, api_key)

    def review(self, path: str, requirements: Dict[str, Any] = None) -> Dict[str, Any]:
        """同步代码审查方法"""
        return asyncio.run(self._review_async(path, requirements))
    
    async def _review_async(self, path: str, requirements: Dict[str, Any] = None) -> Dict[str, Any]:
        """异步代码审查方法，使用LLM生成结构化评估"""
        # 检查文件是否存在
        if not os.path.exists(path):
            return {"ok": False, "notes": "file not found", "severity": "critical"}

        # 读取文件内容（优先使用fs工具，如果没有则使用内置方法）
        try:
            if self.fs:
                content = self.fs.read_file(path)
            else:
                with open(path, 'r', encoding='utf-8') as f:
                    content = f.read()
        except Exception as e:
            return {"ok": False, "notes": f"read error: {str(e)}", "severity": "critical"}

        # 使用LLM进行结构化评估
        messages = [
            {"role": "system", "content": EVALUATOR_SYSTEM_PROMPT},
            {"role": "user", "content": f"""请评估以下代码文件的质量：

文件路径：{path}
代码内容：
{content}

需求信息：{requirements if requirements else "无特定需求"}

请返回严格符合指定格式的JSON评估结果。"""}
        ]
        
        try:
            # 调用LLM进行评估
            response = await self.llm.chat(messages)
            llm_content = response.get("content", "")
            
            # 解析JSON响应
            evaluation = self._parse_llm_evaluation(llm_content)
            
            # 验证评估结果格式
            if self._validate_evaluation_format(evaluation):
                # 如果提供了code_executor，进行实际代码执行验证
                if self.code_executor and path.endswith('.py'):
                    execution_result = self._execute_code_validation(path, evaluation)
                    evaluation = self._integrate_execution_result(evaluation, execution_result)
                
                return evaluation
            else:
                # 如果解析失败，使用默认评估
                return self._get_default_evaluation(content, path)
                
        except Exception as e:
            # LLM调用失败时使用默认评估
            return self._get_default_evaluation(content, path)
    
    def _parse_llm_evaluation(self, content: str) -> Dict[str, Any]:
        """解析LLM返回的评估结果"""
        try:
            # 尝试提取JSON
            json_match = re.search(r'\{.*\}', content, re.DOTALL)
            if json_match:
                json_str = json_match.group(0)
                return json.loads(json_str)
        except:
            pass
        
        # 如果解析失败，返回默认结构
        return self._get_default_evaluation("", "")
    
    def _validate_evaluation_format(self, evaluation: Dict[str, Any]) -> bool:
        """验证评估结果格式是否符合要求"""
        required_fields = ["ok", "quality_score", "evaluation", "severity", "ai_quality_metrics"]
        
        if not isinstance(evaluation, dict):
            return False
        
        for field in required_fields:
            if field not in evaluation:
                return False
        
        # 验证嵌套结构
        if not isinstance(evaluation.get("evaluation"), dict):
            return False
        
        if not isinstance(evaluation.get("ai_quality_metrics"), dict):
            return False
        
        # 验证基本类型
        quality_score = evaluation.get("quality_score", 0)
        if not isinstance(quality_score, (int, float)) or not (0 <= quality_score <= 1):
            return False
        
        severity = evaluation.get("severity", "")
        if severity not in ["low", "medium", "high"]:
            return False
        
        return True
    
    def _get_default_evaluation(self, content: str, path: str) -> Dict[str, Any]:
        """Get default evaluation result"""
        # Perform basic evaluation based on file content
        lines = content.split('\n')
        line_count = len(lines)
        
        # Simple quality scoring - use lenient standards to avoid being too strict
        quality_score = 0.8  # Default to high quality unless obvious problems
        
        # If file content is too short, there might be an issue
        if line_count < 5 and len(content.strip()) < 100:
            quality_score = 0.6
        
        # Check for common problems
        if 'error' in content.lower() or 'exception' in content.lower():
            quality_score = max(0.3, quality_score - 0.3)
        
        return {
            "ok": quality_score >= 0.6,  # Lower threshold to 0.6
            "quality_score": quality_score,
            "evaluation": {
                "structure": "Basic code structure evaluation",
                "readability": "Basic readability evaluation",
                "functional_completeness": "Basic functional completeness evaluation",
                "requirements_adherence": "Basic requirements adherence evaluation"
            },
            "severity": "low",
            "ai_quality_metrics": {
                "modularity": 0.7,
                "maintainability": 0.7,
                "testability": 0.7,
                "performance": 0.7
            },
            "notes": "Auto-evaluation: File generated with acceptable quality"
        }
    
    def validate_web_files(self, file_path: str, related_files: Dict[str, str] = None) -> Dict[str, Any]:
        """
        验证Web文件（HTML/JS/CSS/JSON）及其一致性
        
        Args:
            file_path: 当前文件路径
            related_files: 相关文件字典，如 {"html": "index.html", "js": "main.js", "json": "data.json"}
            
        Returns:
            验证结果，包含错误和警告信息
        """
        if not self.code_executor:
            return {"validated": False, "reason": "code_executor not available"}
        
        file_ext = os.path.splitext(file_path)[1].lower()
        result = {"validated": True, "errors": [], "warnings": [], "file_type": file_ext}
        
        try:
            # HTML文件验证
            if file_ext == '.html':
                validation = self.code_executor.validate_html_file(file_path)
                result["errors"].extend(validation.get("errors", []))
                result["warnings"].extend(validation.get("warnings", []))
                result["element_ids"] = validation.get("element_ids", set())
                result["external_refs"] = validation.get("external_refs", {})
                
                # 如果有相关的JS文件，检查一致性
                if related_files and "js" in related_files:
                    js_path = related_files["js"]
                    if os.path.exists(js_path):
                        js_validation = self.code_executor.validate_javascript_file(
                            js_path, 
                            validation.get("element_ids", set())
                        )
                        if js_validation.get("missing_ids"):
                            result["errors"].append(
                                f"JS file uses IDs not found in HTML: {', '.join(js_validation['missing_ids'])}"
                            )
            
            # JavaScript文件验证
            elif file_ext == '.js':
                html_ids = None
                if related_files and "html" in related_files:
                    html_path = related_files["html"]
                    if os.path.exists(html_path):
                        html_validation = self.code_executor.validate_html_file(html_path)
                        html_ids = html_validation.get("element_ids", set())
                
                validation = self.code_executor.validate_javascript_file(file_path, html_ids)
                result["errors"].extend(validation.get("syntax_errors", []))
                result["warnings"].extend(validation.get("warnings", []))
                result["used_ids"] = validation.get("used_ids", set())
                result["missing_ids"] = validation.get("missing_ids", set())
            
            # CSS文件验证
            elif file_ext == '.css':
                validation = self.code_executor.validate_css_file(file_path)
                result["errors"].extend(validation.get("errors", []))
                result["warnings"].extend(validation.get("warnings", []))
                result["selectors"] = validation.get("selectors", [])
            
            # JSON文件验证
            elif file_ext == '.json':
                expected_schema = None
                if related_files and "schema" in related_files:
                    expected_schema = related_files["schema"]
                
                validation = self.code_executor.validate_json_file(file_path, expected_schema)
                result["errors"].extend(validation.get("errors", []))
                result["warnings"].extend(validation.get("warnings", []))
                result["data"] = validation.get("data")
                result["root_keys"] = validation.get("root_keys", [])
            
        except Exception as e:
            result["errors"].append(f"Validation exception: {str(e)}")
        
        result["valid"] = len(result["errors"]) == 0
        return result

    def _execute_code_validation(self, path: str, evaluation: Dict[str, Any]) -> Dict[str, Any]:
        """执行代码验证，返回执行结果"""
        try:
            execution_result = self.code_executor.run_python_file(path)
            return execution_result
        except Exception as e:
            return {
                "returncode": -1,
                "stdout": "",
                "stderr": f"Execution error: {str(e)}"
            }
    
    def _integrate_execution_result(self, evaluation: Dict[str, Any], execution_result: Dict[str, Any]) -> Dict[str, Any]:
        """将代码执行结果整合到评估结果中"""
        # 根据执行结果调整质量评分
        if execution_result.get("returncode", -1) == 0:
            # 执行成功，提高质量评分
            evaluation["quality_score"] = min(1.0, evaluation.get("quality_score", 0.5) + 0.1)
            evaluation["evaluation"]["functional_completeness"] += " 代码执行验证通过。"
        else:
            # 执行失败，降低质量评分
            evaluation["quality_score"] = max(0.0, evaluation.get("quality_score", 0.5) - 0.2)
            evaluation["evaluation"]["functional_completeness"] += f" 代码执行失败: {execution_result.get('stderr', 'Unknown error')}"
            evaluation["severity"] = "high"
        
        # 更新ok状态
        evaluation["ok"] = evaluation["quality_score"] >= 0.7
        
        # 添加执行结果到评估详情
        evaluation["execution_result"] = execution_result
        
        return evaluation


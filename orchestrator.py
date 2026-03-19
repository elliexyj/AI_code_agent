import json
import time
import os
from datetime import datetime
from enum import Enum
from typing import Dict, List, Any, Optional
from agents.planner import ProjectPlanningAgent
from agents.codegen import CodeGenerationAgent
from agents.evaluator import CodeEvaluationAgent
from tools.filesystem import FileSystemTool
from tools.web_search import BraveSearchTool  # 启用web_search
from tools.code_executor import CodeExecutionTool  # 启用code_executor

def load_api_key():
    """从agents/.env文件加载API密钥"""
    env_file = os.path.join(os.path.dirname(__file__), 'agents', '.env')
    try:
        with open(env_file, 'r', encoding='utf-8') as f:
            for line in f:
                if line.startswith('DASHSCOPE_API_KEY='):
                    return line.strip().split('=', 1)[1]
    except Exception as e:
        print(f"警告: 无法读取API密钥文件 {env_file}: {e}")
    
    # 如果文件读取失败，尝试从环境变量获取
    return os.getenv('DASHSCOPE_API_KEY')


class TaskStatus(Enum):
    """任务状态枚举"""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


class AgentType(Enum):
    """智能体类型枚举"""
    PLANNER = "planner"
    CODEGEN = "codegen"
    EVALUATOR = "evaluator"


class Orchestrator:
    """
    多智能体协作编排器
    实现任务调度、通信管理和状态管理的核心功能
    """
    
    # 统一的质量控制常量
    TARGET_QUALITY_SCORE = 0.7
    MAX_FIX_ATTEMPTS = 5
    
    def __init__(self, output_dir='output', llm_api_key=None, llm_model=None):
        # 加载API密钥
        api_key = llm_api_key or load_api_key()
        if not api_key:
            raise ValueError("未找到API密钥。请确保agents/.env文件中包含DASHSCOPE_API_KEY=your_api_key")
        
        # Core tools
        self.fs = FileSystemTool(base_dir=output_dir)
        self.web_search = BraveSearchTool()  # 启用web_search
        self.code_executor = CodeExecutionTool()  # 启用code_executor

        # Agents (give them access to tools if needed)
        self.planner = ProjectPlanningAgent(api_key=api_key)
        self.planner.tools = {'web_search': self.web_search}  # 启用web_search

        self.codegen = CodeGenerationAgent(fs_tool=self.fs, code_executor=self.code_executor, api_key=api_key)
        self.codegen.tools = {'web_search': self.web_search}  # 启用web_search

        self.evaluator = CodeEvaluationAgent(self.fs, api_key=api_key)
        self.evaluator.tools = {'code_executor': self.code_executor, 'web_search': self.web_search}  # 启用工具

        # Enhanced memory structure for state management
        self.memory = {
            'project_state': {
                'start_time': None,
                'end_time': None,
                'overall_status': 'not_started',
                'current_task_index': 0,
                'progress_percentage': 0.0,
                'estimated_remaining_time': None,
                'current_phase': 'initialization',
                'resource_usage': {
                    'memory_mb': 0,
                    'cpu_percent': 0,
                    'disk_usage_mb': 0
                }
            },
            'task_history': [],  # 记录所有执行过的任务
            'agent_communications': [],  # 智能体间通信记录
            'file_dependencies': {},  # 文件依赖关系
            'error_logs': [],  # 错误日志
            'performance_metrics': {
                'total_execution_time': 0.0,
                'agent_performance': {
                    'planner': {'calls': 0, 'avg_time': 0.0},
                    'codegen': {'calls': 0, 'avg_time': 0.0},
                    'evaluator': {'calls': 0, 'avg_time': 0.0}
                },
                'throughput': {'tasks_per_minute': 0.0},
                'quality_metrics': {
                    'code_quality_score': 0.0,
                    'error_rate': 0.0,
                    'success_rate': 0.0
                }
            },
            'shared_context': {
                'global_variables': {},
                'shared_knowledge': [],
                'decision_log': [],
                'constraints': {}
            },
            'version_control': {
                'file_versions': {},
                'change_history': []
            }
        }
        
        # Task scheduling queue
        self.task_queue = []
        
        # Communication protocols
        self.communication_protocols = {
            'planner_to_codegen': self._planner_to_codegen_protocol,
            'codegen_to_evaluator': self._codegen_to_evaluator_protocol,
            'evaluator_to_codegen': self._evaluator_to_codegen_protocol
        }

    def _planner_to_codegen_protocol(self, plan_data: Dict, file_info: Dict) -> Dict:
        """Planner到Codegen的通信协议"""
        return {
            'message_type': 'task_assignment',
            'plan_context': plan_data,
            'file_spec': file_info,
            'priority': 'high',
            'deadline': None,  # 可扩展为支持截止时间
            'timestamp': datetime.now().isoformat(),
            'protocol_version': '1.0',
            'metadata': {
                'source_agent': 'planner',
                'target_agent': 'codegen',
                'communication_id': f"comm_{int(time.time()*1000)}"
            }
        }

    def _codegen_to_evaluator_protocol(self, file_path: str, content: str) -> Dict:
        """Codegen到Evaluator的通信协议"""
        return {
            'message_type': 'code_submission',
            'file_path': file_path,
            'content_preview': content[:200] + '...' if len(content) > 200 else content,
            'content_length': len(content),
            'language': self._detect_language(file_path),
            'quality_metrics': self._calculate_code_metrics(content),
            'timestamp': datetime.now().isoformat(),
            'protocol_version': '1.0',
            'metadata': {
                'source_agent': 'codegen',
                'target_agent': 'evaluator',
                'communication_id': f"comm_{int(time.time()*1000)}"
            }
        }

    def _evaluator_to_codegen_protocol(self, review_result: Dict, original_content: str) -> Dict:
        """Evaluator到Codegen的通信协议"""
        return {
            'message_type': 'review_feedback',
            'review_result': review_result,
            'original_content_preview': original_content[:200] + '...' if len(original_content) > 200 else original_content,
            'fix_required': not review_result.get('ok', False),
            'suggested_changes': review_result.get('notes', []),
            'severity_level': self._determine_severity(review_result),
            'timestamp': datetime.now().isoformat(),
            'protocol_version': '1.0',
            'metadata': {
                'source_agent': 'evaluator',
                'target_agent': 'codegen',
                'communication_id': f"comm_{int(time.time()*1000)}"
            }
        }

    def _detect_language(self, file_path: str) -> str:
        """检测文件编程语言"""
        extension_map = {
            '.py': 'python',
            '.js': 'javascript',
            '.ts': 'typescript',
            '.java': 'java',
            '.cpp': 'c++',
            '.c': 'c',
            '.go': 'go',
            '.rs': 'rust',
            '.html': 'html',
            '.css': 'css',
            '.json': 'json'
        }
        for ext, lang in extension_map.items():
            if file_path.endswith(ext):
                return lang
        return 'unknown'
    
    def _sort_files_by_dependency(self, files: List[Dict]) -> List[Dict]:
        """按依赖关系排序文件：data -> logic -> style -> view"""
        priority = {
            'data': 0,
            'logic': 1,
            'style': 2,
            'view': 3,
            'detail_view': 3,
            'entry_point': 4,
            'detail_functionality': 2,
            'functionality': 2,
            'styling': 2
        }
        return sorted(files, key=lambda f: priority.get(f.get('role', 'view'), 99))

    def _calculate_code_metrics(self, content: str) -> Dict:
        """计算代码质量指标"""
        lines = content.split('\n')
        return {
            'line_count': len(lines),
            'non_empty_lines': len([l for l in lines if l.strip()]),
            'avg_line_length': sum(len(l) for l in lines) / len(lines) if lines else 0,
            'complexity_estimate': len([l for l in lines if any(keyword in l for keyword in ['if', 'for', 'while', 'def', 'class'])]) / len(lines) if lines else 0
        }

    def _determine_severity(self, review_result: Dict) -> str:
        """确定问题严重级别"""
        notes = review_result.get('notes', '').lower()
        if any(keyword in notes for keyword in ['critical', 'error', 'fatal', 'broken']):
            return 'critical'
        elif any(keyword in notes for keyword in ['warning', 'issue', 'problem']):
            return 'warning'
        elif any(keyword in notes for keyword in ['suggestion', 'improvement', 'enhancement']):
            return 'suggestion'
        else:
            return 'info'

    def _update_project_state(self, key: str, value: Any):
        """更新项目状态"""
        self.memory['project_state'][key] = value
        self._log_state_change(f"Project state updated: {key} = {value}")

    def _log_communication(self, from_agent: AgentType, to_agent: AgentType, message: Dict):
        """记录智能体间通信"""
        communication_record = {
            'from': from_agent.value,
            'to': to_agent.value,
            'message': message,
            'timestamp': datetime.now().isoformat()
        }
        self.memory['agent_communications'].append(communication_record)
        self._log_state_change(f"Communication: {from_agent.value} -> {to_agent.value}")

    def _log_task_execution(self, task_id: str, agent: AgentType, status: TaskStatus, result: Any = None):
        """记录任务执行历史"""
        task_record = {
            'task_id': task_id,
            'agent': agent.value,
            'status': status.value,
            'result': result,
            'timestamp': datetime.now().isoformat(),
            'execution_time': time.time()
        }
        self.memory['task_history'].append(task_record)
        self._log_state_change(f"Task {task_id} executed by {agent.value}: {status.value}")

    def _log_state_change(self, message: str):
        """记录状态变化"""
        print(f"[Orchestrator State] {message}")

    def _update_performance_metrics(self, agent_name: str, execution_time: float):
        """更新性能指标"""
        agent_metrics = self.memory['performance_metrics']['agent_performance'][agent_name]
        agent_metrics['calls'] += 1
        agent_metrics['avg_time'] = (
            (agent_metrics['avg_time'] * (agent_metrics['calls'] - 1) + execution_time) / 
            agent_metrics['calls']
        )

    def _update_progress(self):
        """更新进度信息"""
        total_tasks = len(self.memory['task_history'])
        completed_tasks = len([t for t in self.memory['task_history'] 
                             if t['status'] == TaskStatus.COMPLETED.value])
        
        if total_tasks > 0:
            progress = (completed_tasks / total_tasks) * 100
            self.memory['project_state']['progress_percentage'] = progress
            
            # 简单的剩余时间估算
            if progress > 0:
                elapsed_time = time.time() - self._get_start_timestamp()
                estimated_total_time = elapsed_time / (progress / 100)
                remaining_time = estimated_total_time - elapsed_time
                self.memory['project_state']['estimated_remaining_time'] = remaining_time

    def _get_start_timestamp(self) -> float:
        """获取开始时间戳"""
        start_time_str = self.memory['project_state']['start_time']
        if start_time_str:
            dt = datetime.fromisoformat(start_time_str)
            return dt.timestamp()
        return time.time()

    def _update_shared_context(self, key: str, value: Any, source: str = 'system'):
        """更新共享上下文"""
        self.memory['shared_context']['global_variables'][key] = value
        
        # 记录决策日志
        decision_record = {
            'key': key,
            'value': value,
            'source': source,
            'timestamp': datetime.now().isoformat()
        }
        self.memory['shared_context']['decision_log'].append(decision_record)

    def _track_file_version(self, file_path: str, content: str, operation: str):
        """跟踪文件版本"""
        if file_path not in self.memory['version_control']['file_versions']:
            self.memory['version_control']['file_versions'][file_path] = []
        
        version_record = {
            'version_id': len(self.memory['version_control']['file_versions'][file_path]) + 1,
            'content_hash': hash(content),
            'operation': operation,
            'timestamp': datetime.now().isoformat(),
            'size_bytes': len(content.encode('utf-8'))
        }
        self.memory['version_control']['file_versions'][file_path].append(version_record)
        
        # 记录变更历史
        self.memory['version_control']['change_history'].append({
            'file_path': file_path,
            'version_id': version_record['version_id'],
            'timestamp': version_record['timestamp']
        })

    def get_project_status(self) -> Dict:
        """获取项目状态摘要"""
        return {
            'overall_status': self.memory['project_state']['overall_status'],
            'progress': self.memory['project_state']['progress_percentage'],
            'current_phase': self.memory['project_state']['current_phase'],
            'tasks_completed': len([t for t in self.memory['task_history'] 
                                  if t['status'] == TaskStatus.COMPLETED.value]),
            'total_tasks': len(self.memory['task_history']),
            'errors_count': len(self.memory['error_logs']),
            'communications_count': len(self.memory['agent_communications'])
        }

    def export_memory_snapshot(self) -> Dict:
        """导出内存快照"""
        return {
            'timestamp': datetime.now().isoformat(),
            'project_state': self.memory['project_state'],
            'performance_metrics': self.memory['performance_metrics'],
            'task_summary': {
                'total': len(self.memory['task_history']),
                'completed': len([t for t in self.memory['task_history'] 
                                if t['status'] == TaskStatus.COMPLETED.value]),
                'failed': len([t for t in self.memory['task_history'] 
                             if t['status'] == TaskStatus.FAILED.value])
            },
            'communication_summary': {
                'total': len(self.memory['agent_communications']),
                'by_agent': self._summarize_communications()
            }
        }

    def _summarize_communications(self) -> Dict:
        """总结通信记录"""
        summary = {}
        for comm in self.memory['agent_communications']:
            key = f"{comm['from']}_to_{comm['to']}"
            summary[key] = summary.get(key, 0) + 1
        return summary

    def _update_error_metrics(self):
        """更新错误率指标"""
        total_tasks = len(self.memory['task_history'])
        failed_tasks = len([t for t in self.memory['task_history'] 
                          if t['status'] == TaskStatus.FAILED.value])
        
        if total_tasks > 0:
            error_rate = (failed_tasks / total_tasks) * 100
            success_rate = 100 - error_rate
            
            self.memory['performance_metrics']['quality_metrics']['error_rate'] = error_rate
            self.memory['performance_metrics']['quality_metrics']['success_rate'] = success_rate
            
            # 计算代码质量分数（基于错误率和成功率的综合评分）
            quality_score = max(0, 100 - (error_rate * 2))  # 错误率权重加倍
            self.memory['performance_metrics']['quality_metrics']['code_quality_score'] = quality_score

    def _calculate_throughput(self):
        """计算吞吐量指标"""
        if self.memory['project_state']['start_time'] and self.memory['project_state']['end_time']:
            start_dt = datetime.fromisoformat(self.memory['project_state']['start_time'])
            end_dt = datetime.fromisoformat(self.memory['project_state']['end_time'])
            duration_minutes = (end_dt - start_dt).total_seconds() / 60
            
            if duration_minutes > 0:
                tasks_per_minute = len(self.memory['task_history']) / duration_minutes
                self.memory['performance_metrics']['throughput']['tasks_per_minute'] = tasks_per_minute

    def _schedule_next_task(self, current_task_result: Any = None) -> Optional[Dict]:
        """智能任务调度：决定下一个执行的任务"""
        if not self.task_queue:
            return None
        
        # 简单的先进先出调度策略
        next_task = self.task_queue.pop(0)
        
        # 检查任务依赖关系
        dependencies = next_task.get('dependencies', [])
        for dep in dependencies:
            dep_task = next((t for t in self.memory['task_history'] if t['task_id'] == dep), None)
            if not dep_task or dep_task['status'] != TaskStatus.COMPLETED.value:
                # 依赖任务未完成，重新排队
                self.task_queue.append(next_task)
                return None
        
        return next_task

    def _determine_task_completion(self) -> bool:
        """确定任务完成状态"""
        # 检查所有任务是否完成
        completed_tasks = [t for t in self.memory['task_history'] 
                         if t['status'] == TaskStatus.COMPLETED.value]
        failed_tasks = [t for t in self.memory['task_history'] 
                       if t['status'] == TaskStatus.FAILED.value]
        
        total_tasks = len(self.memory['task_history'])
        
        if failed_tasks:
            self._update_project_state('overall_status', 'failed')
            return True
        
        if len(completed_tasks) == total_tasks and total_tasks > 0:
            self._update_project_state('overall_status', 'completed')
            return True
        
        return False

    def run(self, user_task: str):
        """执行多智能体协作流程"""
        # 初始化项目状态并保存原始任务
        self.memory['original_user_task'] = user_task
        self._update_project_state('start_time', datetime.now().isoformat())
        self._update_project_state('overall_status', 'in_progress')
        self._update_project_state('current_phase', 'planning')
        
        print('[Orchestrator] Received task:')
        print(user_task)

        # 阶段1: 规划阶段
        self._log_state_change("Starting planning phase")
        start_time = time.time()
        plan = self.planner.plan(user_task)
        execution_time = time.time() - start_time
        
        self._update_performance_metrics('planner', execution_time)
        self._log_task_execution('planning_phase', AgentType.PLANNER, TaskStatus.COMPLETED, plan)
        
        # 提取并保存项目规范（如果存在）
        project_spec = plan.get('project_specification', {})
        if project_spec:
            print('[Orchestrator] Project specification detected - all agents will follow this standard')
            self.memory['project_specification'] = project_spec
            print(f"  - Data schemas: {list(project_spec.get('data_schemas', {}).keys())}")
            print(f"  - Interface contracts: {list(project_spec.get('interface_contracts', {}).keys())}")
        else:
            print('[Orchestrator] Warning: No project specification found in plan')
            self.memory['project_specification'] = {}
        
        print('[Orchestrator] Plan:')
        
        # 构建任务队列
        if isinstance(plan, dict) and 'task_list' in plan:
            for i, task_data in enumerate(plan['task_list']):
                task_id = f"task_{i+1}"
                # 按依赖顺序排序文件：data -> logic -> style -> view
                sorted_files = self._sort_files_by_dependency(task_data.get('files', []))
                task_item = {
                    'task_id': task_id,
                    'description': task_data['task'],
                    'files': sorted_files,
                    'dependencies': [],  # 可以扩展为支持复杂依赖
                    'agent': AgentType.CODEGEN
                }
                self.task_queue.append(task_item)
                
                print(f" {i+1}. {task_data['task']} -> files: {sorted_files}")
        
        # 阶段2: 执行任务队列
        self._log_state_change("Starting execution phase")
        self._update_project_state('current_phase', 'execution')
        
        while self.task_queue:
            current_task = self._schedule_next_task()
            if not current_task:
                continue
            
            # 执行当前任务
            for file_info in current_task['files']:
                try:
                    # 通信管理: Planner -> Codegen
                    comm_message = self._planner_to_codegen_protocol(plan, file_info)
                    self._log_communication(AgentType.PLANNER, AgentType.CODEGEN, comm_message)
                    
                    # 代码生成 - 传递完整上下文包括原始任务
                    path = self.fs.resolve(file_info['path'])
                    codegen_start = time.time()
                    # 增强context以包含原始用户任务
                    enhanced_context = plan.copy() if isinstance(plan, dict) else {'plan': plan}
                    enhanced_context['task_description'] = self.memory.get('original_user_task', '')
                    content = self.codegen.generate(file_info, context=enhanced_context)
                    codegen_time = time.time() - codegen_start
                    
                    self._update_performance_metrics('codegen', codegen_time)
                    
                    # Write file and verify it was written
                    self.fs.write_file(path, content)
                    self._track_file_version(path, content, 'create')
                    print(f"[Orchestrator] Wrote {path} ({len(content)} bytes)")
                    
                    # Skip evaluation if content is empty (likely a generation failure)
                    if not content or len(content.strip()) < 10:
                        print(f"[Orchestrator] Warning: Generated content is empty or too short for {path}")
                        self._log_task_execution(current_task['task_id'], current_task['agent'], TaskStatus.FAILED, "Empty content generated")
                        continue
                    
                    # 通信管理: Codegen -> Evaluator
                    eval_comm = self._codegen_to_evaluator_protocol(path, content)
                    self._log_communication(AgentType.CODEGEN, AgentType.EVALUATOR, eval_comm)
                    
                    # 代码评估 - 只进行一次,避免过度严格
                    eval_start = time.time()
                    
                    # 对Web文件进行额外验证
                    web_validation_result = None
                    file_ext = os.path.splitext(path)[1].lower()
                    if file_ext in ['.html', '.js', '.css', '.json']:
                        # 查找相关文件
                        related_files = self._find_related_web_files(path, plan.get('task_list', []))
                        web_validation_result = self.evaluator.validate_web_files(path, related_files)
                        
                        if not web_validation_result.get('valid', True):
                            print(f"[Orchestrator] Web file validation found issues in {path}:")
                            for error in web_validation_result.get('errors', []):
                                print(f"  ERROR: {error}")
                            for warning in web_validation_result.get('warnings', []):
                                print(f"  WARNING: {warning}")
                    
                    review = self.evaluator.review(path)
                    
                    # 将Web验证结果整合到review中
                    if web_validation_result and not web_validation_result.get('valid', True):
                        review['ok'] = False
                        review['quality_score'] = min(review.get('quality_score', 0.8), 0.5)
                        if 'notes' not in review:
                            review['notes'] = ''
                        review['notes'] += f" Web validation errors: {'; '.join(web_validation_result.get('errors', []))}"
                    
                    eval_time = time.time() - eval_start
                    
                    self._update_performance_metrics('evaluator', eval_time)
                    
                    quality_score = review.get('quality_score', 0)
                    
                    # Attempt fix if evaluator marks as not ok, regardless of score
                    # This ensures consistency between evaluator's ok flag and orchestrator's actions
                    if not review['ok']:
                        # 获取评估信息，优先使用notes字段，如果没有则使用evaluation信息
                        notes = review.get('notes', '')
                        if not notes and 'evaluation' in review:
                            evaluation_info = review['evaluation']
                            notes = ", ".join([f"{k}: {v}" for k, v in evaluation_info.items()])
                        
                        print(f"[Orchestrator] Evaluator requested changes: {notes}")
                        print(f"[Orchestrator] Quality score: {quality_score} (ok={review['ok']}) - attempting fix")
                        
                        # 通信管理: Evaluator -> Codegen
                        fix_comm = self._evaluator_to_codegen_protocol(review, content)
                        self._log_communication(AgentType.EVALUATOR, AgentType.CODEGEN, fix_comm)
                        
                        # 代码修复 - 持续修复直到达到目标分数或最大尝试次数
                        fixed_content = content
                        best_content = content
                        best_score = quality_score
                        
                        for fix_attempt in range(self.MAX_FIX_ATTEMPTS):
                            try:
                                fix_start = time.time()
                                print(f"[Orchestrator] Fix attempt {fix_attempt+1}/{self.MAX_FIX_ATTEMPTS} for {path} (current score: {best_score:.2f}, target: {self.TARGET_QUALITY_SCORE})")
                                
                                fixed = self.codegen.fix(fixed_content, review)
                                fix_time = time.time() - fix_start
                                
                                self._update_performance_metrics('codegen', fix_time)
                                
                                # Check if fix produced valid content
                                if not fixed or len(fixed.strip()) < max(50, len(content.strip()) * 0.3):
                                    print(f"[Orchestrator] Fix attempt {fix_attempt+1} produced insufficient content, retrying with original...")
                                    # 如果修复失败，重新用原始内容和更详细的错误信息再试
                                    if fix_attempt < self.MAX_FIX_ATTEMPTS - 1:
                                        fixed_content = content  # 重置为原始内容
                                        review['notes'] = review.get('notes', '') + f" [Previous fix attempt failed to generate valid content]"
                                        continue
                                    else:
                                        print(f"[Orchestrator] All fix attempts produced invalid content, keeping best version (score: {best_score:.2f})")
                                        break
                                
                                # Re-evaluate the fixed version
                                self.fs.write_file(path, fixed)
                                self._track_file_version(path, fixed, f'fix_attempt_{fix_attempt+1}')
                                
                                # Quick re-evaluation
                                reeval = self.evaluator.review(path)
                                new_score = reeval.get('quality_score', 0)
                                
                                print(f"[Orchestrator] Fix attempt {fix_attempt+1} score: {new_score:.2f} (was: {best_score:.2f})")
                                
                                # 更新最佳版本
                                if new_score > best_score:
                                    best_content = fixed
                                    best_score = new_score
                                    print(f"[Orchestrator] New best version for {path} (score improved to {best_score:.2f})")
                                
                                # 检查是否达到目标分数
                                if new_score >= self.TARGET_QUALITY_SCORE:
                                    print(f"[Orchestrator] Target score reached! {path} score: {new_score:.2f} >= {self.TARGET_QUALITY_SCORE}")
                                    fixed_content = fixed
                                    break
                                elif fix_attempt < self.MAX_FIX_ATTEMPTS - 1:
                                    # 继续修复，使用新的评估结果
                                    print(f"[Orchestrator] Score {new_score:.2f} below target {self.TARGET_QUALITY_SCORE}, continuing fixes...")
                                    fixed_content = fixed
                                    review = reeval  # Use new evaluation for next attempt
                                else:
                                    # 最后一次尝试，保留最佳版本
                                    print(f"[Orchestrator] Max attempts reached. Using best version with score {best_score:.2f}")
                                    if best_content != fixed:
                                        self.fs.write_file(path, best_content)
                                        self._track_file_version(path, best_content, 'final_best')
                                
                                # 记录修复任务
                                self._log_task_execution(f"fix_{current_task['task_id']}_attempt_{fix_attempt+1}", AgentType.CODEGEN, TaskStatus.COMPLETED)
                                
                            except Exception as fix_error:
                                print(f"[Orchestrator] Fix attempt {fix_attempt+1} failed for {path}: {fix_error}")
                                if fix_attempt == self.MAX_FIX_ATTEMPTS - 1:
                                    print(f"[Orchestrator] All fix attempts failed, keeping original")
                                    self.fs.write_file(path, content)
                    
                    elif quality_score >= 0.5:
                        print(f"[Orchestrator] Quality score {quality_score} is acceptable for {path}")
                    
                    # 记录任务完成 - 文件已成功生成
                    self._log_task_execution(current_task['task_id'], current_task['agent'], TaskStatus.COMPLETED)
                    
                    # 更新进度
                    self._update_progress()
                    
                except Exception as e:
                    # 错误处理
                    error_record = {
                        'task_id': current_task['task_id'],
                        'error': str(e),
                        'timestamp': datetime.now().isoformat()
                    }
                    self.memory['error_logs'].append(error_record)
                    self._log_task_execution(current_task['task_id'], current_task['agent'], TaskStatus.FAILED, str(e))
                    print(f"[Orchestrator] Task {current_task['task_id']} failed: {e}")
                    
                    # 更新错误率指标
                    self._update_error_metrics()
        
        # 阶段3: 完成处理
        self._update_project_state('end_time', datetime.now().isoformat())
        self._update_project_state('current_phase', 'completion')
        
        # 计算最终性能指标
        self._calculate_throughput()
        self._update_error_metrics()
        
        # 确定最终完成状态
        if self._determine_task_completion():
            print(f'[Orchestrator] All tasks completed. Output written to {self.fs.base_dir}')
            print(f'[Orchestrator] Project status: {self.memory["project_state"]["overall_status"]}')
        else:
            print('[Orchestrator] Some tasks may have failed. Check error logs.')
    
    def _find_related_web_files(self, current_file: str, task_list: List[Dict]) -> Dict[str, str]:
        """
        查找与当前文件相关的其他Web文件
        
        Args:
            current_file: 当前文件路径
            task_list: 任务列表
            
        Returns:
            相关文件字典，如 {"html": "index.html", "js": "main.js"}
        """
        related = {}
        current_ext = os.path.splitext(current_file)[1].lower()
        current_dir = os.path.dirname(current_file)
        current_base = os.path.basename(current_file).replace(current_ext, '')
        
        # 根据当前文件类型查找相关文件
        for task in task_list:
            task_path = task.get('path', '')
            if not task_path or task_path == current_file:
                continue
            
            task_ext = os.path.splitext(task_path)[1].lower()
            task_dir = os.path.dirname(task_path)
            task_base = os.path.basename(task_path).replace(task_ext, '')
            
            # 同目录或相邻目录的相关文件
            is_related = (
                task_dir == current_dir or  # 同目录
                task_dir.startswith(current_dir) or  # 子目录
                current_dir.startswith(task_dir) or  # 父目录
                task_base == current_base  # 同名不同扩展名
            )
            
            if is_related:
                if task_ext == '.html':
                    related['html'] = task_path
                elif task_ext == '.js':
                    related['js'] = task_path
                elif task_ext == '.css':
                    related['css'] = task_path
                elif task_ext == '.json':
                    related['json'] = task_path
        
        return related
        
        # 输出执行摘要
        self._print_execution_summary()

    def _print_execution_summary(self):
        """打印执行摘要"""
        print("\n" + "="*50)
        print("EXECUTION SUMMARY")
        print("="*50)
        
        completed = len([t for t in self.memory['task_history'] if t['status'] == TaskStatus.COMPLETED.value])
        failed = len([t for t in self.memory['task_history'] if t['status'] == TaskStatus.FAILED.value])
        total = len(self.memory['task_history'])
        
        print(f"Total tasks: {total}")
        print(f"Completed: {completed}")
        print(f"Failed: {failed}")
        print(f"Success rate: {completed/total*100:.1f}%" if total > 0 else "Success rate: N/A")
        
        if self.memory['error_logs']:
            print(f"\nErrors encountered: {len(self.memory['error_logs'])}")
            for error in self.memory['error_logs'][:3]:  # 显示前3个错误
                print(f"  - {error['task_id']}: {error['error']}")
        
        print("="*50)
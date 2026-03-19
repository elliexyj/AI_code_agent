#!/usr/bin/env python3
"""
测试脚本：验证修改后的智能体返回值格式是否符合通信协议要求
"""

import sys
import os
import json

# 添加agents目录到Python路径
sys.path.append(os.path.join(os.path.dirname(__file__), '.'))

from agents.planner import ProjectPlanningAgent
from agents.codegen import CodeGenerationAgent
from agents.evaluator import CodeEvaluationAgent


def test_planner_agent():
    """测试Planner智能体的返回值格式"""
    print("=" * 60)
    print("测试 Planner Agent")
    print("=" * 60)
    
    planner = ProjectPlanningAgent()
    
    # 测试用例
    test_task = "创建一个简单的Python计算器程序，包含加减乘除功能"
    
    print(f"输入任务: {test_task}")
    
    try:
        plan = planner.plan(test_task)
        print("Planner返回结果:")
        print(json.dumps(plan, indent=2, ensure_ascii=False))
        
        # 验证格式
        required_fields = ['task_list', 'estimated_time', 'priority', 'dependencies']
        if isinstance(plan, dict):
            for field in required_fields:
                if field in plan:
                    print(f"✓ 包含必需字段: {field}")
                else:
                    print(f"✗ 缺少字段: {field}")
            
            # 验证task_list结构
            if 'task_list' in plan and isinstance(plan['task_list'], list):
                print(f"✓ task_list是列表，包含 {len(plan['task_list'])} 个任务")
                for i, task in enumerate(plan['task_list']):
                    if isinstance(task, dict) and 'task' in task:
                        print(f"  ✓ 任务 {i+1}: {task['task']}")
                    else:
                        print(f"  ✗ 任务 {i+1} 格式不正确")
        else:
            print("✗ Planner返回的不是字典格式")
            
    except Exception as e:
        print(f"Planner测试失败: {e}")
    
    print()


def test_codegen_agent():
    """测试CodeGen智能体的返回值格式"""
    print("=" * 60)
    print("测试 CodeGen Agent")
    print("=" * 60)
    
    codegen = CodeGenerationAgent()
    
    # 测试用例
    test_file_info = {
        'path': 'calculator.py',
        'description': '创建一个简单的计算器类'
    }
    
    print(f"输入文件信息: {test_file_info}")
    
    try:
        content = codegen.generate(test_file_info)
        print("CodeGen返回结果:")
        print("=" * 40)
        print(content)
        print("=" * 40)
        
        # 验证格式
        if content:
            print("✓ 返回了非空内容")
            
            # 检查是否包含代码块标记
            if '```' in content:
                print("✗ 内容中包含代码块标记（应该只返回纯代码）")
            else:
                print("✓ 内容中没有代码块标记")
                
            # 检查是否包含解释性文本
            skip_phrases = ['here is', 'here are', 'here\'s', 'the code', 'the following']
            has_explanatory_text = any(phrase in content.lower() for phrase in skip_phrases)
            
            if has_explanatory_text:
                print("✗ 内容中包含解释性文本（应该只返回纯代码）")
            else:
                print("✓ 内容中没有明显的解释性文本")
                
            # 检查是否包含Python代码特征
            python_keywords = ['def ', 'class ', 'import ', 'from ', 'print(', 'if ', 'for ', 'while ']
            has_python_code = any(keyword in content for keyword in python_keywords)
            
            if has_python_code:
                print("✓ 内容中包含Python代码特征")
            else:
                print("✗ 内容中可能不包含有效的Python代码")
        else:
            print("✗ 返回了空内容")
            
    except Exception as e:
        print(f"CodeGen测试失败: {e}")
    
    print()


def test_evaluator_agent():
    """测试Evaluator智能体的返回值格式"""
    print("=" * 60)
    print("测试 Evaluator Agent")
    print("=" * 60)
    
    evaluator = CodeEvaluationAgent()
    
    # 创建一个测试文件
    test_content = """
def add(a, b):
    return a + b

def subtract(a, b):
    return a - b

def multiply(a, b):
    return a * b

def divide(a, b):
    if b == 0:
        return "Error: Division by zero"
    return a / b
"""
    
    test_file_path = 'test_calculator.py'
    with open(test_file_path, 'w', encoding='utf-8') as f:
        f.write(test_content)
    
    print(f"测试文件: {test_file_path}")
    
    try:
        review = evaluator.review(test_file_path)
        print("Evaluator返回结果:")
        print(json.dumps(review, indent=2, ensure_ascii=False))
        
        # 验证格式
        required_fields = ['ok', 'quality_score', 'evaluation', 'severity', 'ai_quality_metrics']
        if isinstance(review, dict):
            for field in required_fields:
                if field in review:
                    print(f"✓ 包含必需字段: {field}")
                else:
                    print(f"✗ 缺少字段: {field}")
            
            # 验证嵌套结构
            if isinstance(review.get('evaluation'), dict):
                eval_fields = ['structure', 'readability', 'functional_completeness', 'requirements_adherence']
                for field in eval_fields:
                    if field in review['evaluation']:
                        print(f"✓ 评估字段 '{field}' 存在")
                    else:
                        print(f"✗ 评估字段 '{field}' 缺失")
            else:
                print("✗ 'evaluation' 字段不是字典格式")
                
            if isinstance(review.get('ai_quality_metrics'), dict):
                metric_fields = ['modularity', 'maintainability', 'testability', 'performance']
                for field in metric_fields:
                    if field in review['ai_quality_metrics']:
                        print(f"✓ 质量指标 '{field}' 存在")
                    else:
                        print(f"✗ 质量指标 '{field}' 缺失")
            else:
                print("✗ 'ai_quality_metrics' 字段不是字典格式")
                
            # 验证数据类型
            quality_score = review.get('quality_score', 0)
            if isinstance(quality_score, (int, float)) and 0 <= quality_score <= 1:
                print(f"✓ quality_score 值有效: {quality_score}")
            else:
                print(f"✗ quality_score 值无效: {quality_score}")
                
            severity = review.get('severity', '')
            if severity in ['low', 'medium', 'high']:
                print(f"✓ severity 值有效: {severity}")
            else:
                print(f"✗ severity 值无效: {severity}")
                
            ok_status = review.get('ok')
            if isinstance(ok_status, bool):
                print(f"✓ ok 状态有效: {ok_status}")
            else:
                print(f"✗ ok 状态无效: {ok_status}")
        else:
            print("✗ Evaluator返回的不是字典格式")
            
    except Exception as e:
        print(f"Evaluator测试失败: {e}")
    finally:
        # 清理测试文件
        if os.path.exists(test_file_path):
            os.remove(test_file_path)
    
    print()


def test_orchestrator_compatibility():
    """测试智能体返回值是否适配Orchestrator调度过程"""
    print("=" * 60)
    print("测试 Orchestrator 兼容性")
    print("=" * 60)
    
    # 模拟Orchestrator中的关键检查逻辑
    print("1. 检查Planner返回值是否适配任务队列构建:")
    
    planner = ProjectPlanningAgent()
    test_task = "创建一个简单的Python应用"
    
    try:
        plan = planner.plan(test_task)
        
        # 模拟Orchestrator的任务队列构建逻辑
        if isinstance(plan, dict) and 'task_list' in plan:
            task_queue = []
            for i, task_data in enumerate(plan['task_list']):
                if isinstance(task_data, dict) and 'task' in task_data:
                    task_id = f"task_{i+1}"
                    task_item = {
                        'task_id': task_id,
                        'description': task_data['task'],
                        'files': task_data.get('files', []),
                        'dependencies': [],
                        'agent': 'codegen'
                    }
                    task_queue.append(task_item)
                    print(f"✓ 成功构建任务: {task_data['task']}")
                else:
                    print("✗ 任务数据格式不正确")
            
            print(f"✓ 成功构建任务队列，包含 {len(task_queue)} 个任务")
        else:
            print("✗ Planner返回值格式不兼容任务队列构建")
            
    except Exception as e:
        print(f"Planner兼容性测试失败: {e}")
    
    print("\n2. 检查CodeGen返回值是否适配文件写入:")
    
    codegen = CodeGenerationAgent()
    test_file_info = {'path': 'test.py', 'description': '测试文件'}
    
    try:
        content = codegen.generate(test_file_info)
        
        # 模拟Orchestrator的文件写入逻辑
        if content and isinstance(content, str):
            # 检查内容是否可以直接写入文件
            test_path = 'test_output.py'
            with open(test_path, 'w', encoding='utf-8') as f:
                f.write(content)
            
            # 验证文件内容
            with open(test_path, 'r', encoding='utf-8') as f:
                written_content = f.read()
            
            if written_content == content:
                print("✓ CodeGen返回值可以正确写入文件")
            else:
                print("✗ 文件写入后内容不一致")
                
            # 清理测试文件
            if os.path.exists(test_path):
                os.remove(test_path)
        else:
            print("✗ CodeGen返回值格式不兼容文件写入")
            
    except Exception as e:
        print(f"CodeGen兼容性测试失败: {e}")
    
    print("\n3. 检查Evaluator返回值是否适配质量检查逻辑:")
    
    evaluator = CodeEvaluationAgent()
    
    # 创建一个简单的测试文件
    test_content = "print('Hello, World!')"
    test_file_path = 'test_eval.py'
    with open(test_file_path, 'w', encoding='utf-8') as f:
        f.write(test_content)
    
    try:
        review = evaluator.review(test_file_path)
        
        # 模拟Orchestrator的质量检查逻辑
        if isinstance(review, dict):
            # 检查ok字段是否存在
            if 'ok' in review:
                ok_status = review['ok']
                if isinstance(ok_status, bool):
                    print(f"✓ Evaluator返回有效的ok状态: {ok_status}")
                    
                    # 模拟修复流程触发条件
                    if not ok_status:
                        print("✓ 可以正确触发代码修复流程")
                    else:
                        print("✓ 代码质量合格，无需修复")
                else:
                    print("✗ ok状态不是布尔值")
            else:
                print("✗ 缺少ok字段")
                
            # 检查severity字段
            if 'severity' in review:
                severity = review['severity']
                if severity in ['low', 'medium', 'high']:
                    print(f"✓ Evaluator返回有效的severity: {severity}")
                else:
                    print(f"✗ severity值无效: {severity}")
            else:
                print("✗ 缺少severity字段")
        else:
            print("✗ Evaluator返回值格式不兼容质量检查")
            
    except Exception as e:
        print(f"Evaluator兼容性测试失败: {e}")
    finally:
        # 清理测试文件
        if os.path.exists(test_file_path):
            os.remove(test_file_path)
    
    print()


def main():
    """主测试函数"""
    print("开始测试修改后的智能体返回值格式...")
    print()
    
    # 运行所有测试
    test_planner_agent()
    test_codegen_agent()
    test_evaluator_agent()
    test_orchestrator_compatibility()
    
    print("=" * 60)
    print("测试完成")
    print("=" * 60)


if __name__ == "__main__":
    main()
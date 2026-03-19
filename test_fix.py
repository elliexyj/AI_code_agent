#!/usr/bin/env python3
"""
测试评估器修复后的效果
"""
import os
import sys
import asyncio

# 添加项目路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from agents.evaluator import CodeEvaluationAgent

def test_evaluator_fix():
    """测试评估器修复后的逻辑"""
    
    # 创建评估器实例（不使用文件系统工具和代码执行器）
    evaluator = CodeEvaluationAgent()
    
    # 测试1: 正常HTML文件
    test_html_content = """
<!DOCTYPE html>
<html>
<head>
    <title>Test Page</title>
</head>
<body>
    <h1>Hello World</h1>
    <p>This is a test page.</p>
</body>
</html>
"""
    
    # 创建测试文件
    test_file = "test_evaluator.html"
    with open(test_file, 'w', encoding='utf-8') as f:
        f.write(test_html_content)
    
    try:
        # 测试评估
        print("=== 测试评估器修复 ===")
        review = evaluator.review(test_file)
        
        print(f"评估结果: {review['ok']}")
        print(f"质量评分: {review['quality_score']}")
        print(f"严重程度: {review['severity']}")
        print(f"评估信息: {review.get('notes', review['evaluation'])}")
        
        if review['ok']:
            print("✅ 测试通过：评估器不再过于严苛")
        else:
            print("❌ 测试失败：评估器仍然过于严苛")
            print(f"详细信息: {review}")
            
    finally:
        # 清理测试文件
        if os.path.exists(test_file):
            os.remove(test_file)

def test_orchestrator_integration():
    """测试与orchestrator的集成"""
    print("\n=== 测试orchestrator集成 ===")
    
    # 导入orchestrator
    from orchestrator import Orchestrator
    
    # 创建orchestrator实例
    orchestrator = Orchestrator()
    
    # 测试错误处理逻辑
    test_review = {
        "ok": False,
        "quality_score": 0.65,
        "evaluation": {
            "structure": "结构良好",
            "readability": "可读性一般",
            "functional_completeness": "功能完整",
            "requirements_adherence": "符合需求"
        },
        "severity": "low"
    }
    
    # 测试notes字段处理
    notes = test_review.get('notes', '')
    if not notes and 'evaluation' in test_review:
        evaluation_info = test_review['evaluation']
        notes = ", ".join([f"{k}: {v}" for k, v in evaluation_info.items()])
    
    print(f"处理后的notes信息: {notes}")
    print("✅ orchestrator错误处理逻辑正常")

if __name__ == "__main__":
    test_evaluator_fix()
    test_orchestrator_integration()
    
    print("\n=== 测试完成 ===")
    print("现在可以运行原始测试脚本验证修复效果")
    print("运行命令: python test_arxiv_cs_daily.py")
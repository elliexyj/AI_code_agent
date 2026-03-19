#!/usr/bin/env python3
"""
arXiv CS Daily 网页生成测试脚本
根据COMP7103C课程作业要求测试多智能体系统
"""

import os
import time
from datetime import datetime
from orchestrator import Orchestrator

def test_arxiv_cs_daily():
    """测试arXiv CS Daily网页生成功能"""
    
    print("=" * 60)
    print("arXiv CS Daily 网页生成测试")
    print("=" * 60)
    
    # 创建输出目录
    output_dir = 'arxiv_cs_daily_output'
    os.makedirs(output_dir, exist_ok=True)
    
    # 初始化编排器
    print("初始化多智能体系统...")
    orchestrator = Orchestrator(output_dir=output_dir)
    
    # 根据课程要求构建任务描述
    task_description = """
Build an "arXiv CS Daily" webpage with three core functionalities to deliver a streamlined experience for tracking daily computer science preprints:

1. Domain-Specific Navigation System
Implement categorized navigation based on arXiv's primary CS fields (cs.AI, cs.TH, cs.SY, etc.). This enables users to quickly filter and switch between major subfields, ensuring easy access to their areas of interest.

2. Daily Updated Paper List
Create a daily updated list displaying the latest papers with essential details only. Each entry may include the paper title (hyperlinked to its detail page), submission time, and the specific arXiv field tag (e.g., [cs.CV]).

3. Dedicated Paper Detail Page
Design a comprehensive detail page that centralizes critical resources: direct PDF link (hosted on arXiv), core metadata (title, authors with affiliations, submission date), and citation generation tools supporting common formats (BibTeX, standard academic citation) with one-click copy functionality.

Technical Requirements:
- Create a complete static website
- Use modern web technologies (HTML5, CSS3, JavaScript)
- Ensure responsive design for mobile and desktop
- Include sample data for demonstration
- Provide clear navigation and user interface
"""
    
    print("任务描述:")
    print("-" * 40)
    print(task_description)
    print("-" * 40)
    
    # 开始执行任务
    print("\n开始执行任务...")
    start_time = time.time()
    
    try:
        result = orchestrator.run(task_description)
        
        end_time = time.time()
        execution_time = end_time - start_time
        
        print(f"\n任务执行完成! 耗时: {execution_time:.2f}秒")
        
        # 显示结果
        print("\n生成的文件列表:")
        print("-" * 40)
        if os.path.exists(output_dir):
            for root, dirs, files in os.walk(output_dir):
                for file in files:
                    file_path = os.path.join(root, file)
                    file_size = os.path.getsize(file_path)
                    print(f"  {file_path} ({file_size} bytes)")
        
        # 检查主要文件（考虑路径不一致的情况）
        main_files = [
            ('index.html', ['index.html', 'src/index.html']),
            ('papers.json', ['papers.json', 'data/papers.json', 'src/data/papers.json', 'src/data/sample_papers.json', 'src/data/sample-papers.json', 'data/sample_papers.json', 'data/sample-papers.json']),
            ('detail.html', ['detail.html', 'src/detail.html', 'templates/detail.html'])
        ]
        print("\n主要文件检查:")
        print("-" * 40)
        for file_name, possible_paths in main_files:
            found = False
            found_at_other_path = None
            for rel_path in possible_paths:
                file_path = os.path.join(output_dir, rel_path)
                if os.path.exists(file_path):
                    print(f"  [OK] {file_name} - Generated ({rel_path})")
                    # 显示文件预览
                    try:
                        with open(file_path, 'r', encoding='utf-8') as f:
                            content = f.read()
                            print(f"    内容长度: {len(content)} 字符")
                            if len(content) < 500:  # 如果内容很短，显示部分内容
                                preview = content[:200].replace('\n', ' ')
                                print(f"    预览: {preview}...")
                    except Exception as e:
                        print(f"    读取失败: {e}")
                    found = True
                    break

            # 如果在预设路径没找到，再在整个输出目录中搜索同名文件
            if not found:
                for root, _, files in os.walk(output_dir):
                    for f in files:
                        if f == file_name:
                            rel = os.path.relpath(os.path.join(root, f), output_dir)
                            found_at_other_path = rel
                            break
                    if found_at_other_path:
                        break

            if not found and found_at_other_path:
                print(f"  [~] {file_name} - Found at different path: {found_at_other_path}")
            elif not found:
                print(f"  [X] {file_name} - Not found")
        
        print("\nTest completed!")
        
    except Exception as e:
        print(f"\n任务执行失败: {e}")
        print("请检查系统配置和依赖项")

def quick_test():
    """快速测试功能"""
    print("\n快速测试模式...")
    
    # 简化任务描述
    simple_task = "Create a simple arXiv CS Daily webpage with navigation, paper list, and detail page."
    
    orchestrator = Orchestrator(output_dir='quick_test_output')
    
    try:
        result = orchestrator.run(simple_task)
        print("快速测试完成!")
    except Exception as e:
        print(f"快速测试失败: {e}")

if __name__ == '__main__':
    print("arXiv CS Daily 测试脚本")
    print("选择测试模式:")
    print("1. 完整测试")
    print("2. 快速测试")
    
    try:
        choice = input("请输入选择 (1 或 2): ").strip()
        
        if choice == '1':
            test_arxiv_cs_daily()
        elif choice == '2':
            quick_test()
        else:
            print("无效选择，使用完整测试模式")
            test_arxiv_cs_daily()
    except KeyboardInterrupt:
        print("\n测试被用户中断")
    except Exception as e:
        print(f"测试过程中出错: {e}")
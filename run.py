import os
from orchestrator import Orchestrator


if __name__ == '__main__':
    os.makedirs('output', exist_ok=True)
    orchestrator = Orchestrator(output_dir='output')
    # Example natural-language task
    task = 'Create an arXiv CS Daily static website with an index.html, a daily JSON of papers, and a detail page.'
    orchestrator.run(task)
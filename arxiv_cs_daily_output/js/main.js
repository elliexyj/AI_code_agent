const papersData = [
  {
    "id": "1",
    "title": "WebLINX: Real-World Website Navigation with Multi-Turn Dialogue",
    "authors": ["Xing Han Lü", "Yunfan Jiang", "Shuyan Zhou"],
    "submissionDate": "2024-09-10",
    "arxivId": "2402.05930",
    "categories": ["cs.AI"],
    "pdfUrl": "https://arxiv.org/pdf/2402.05930"
  },
  {
    "id": "2",
    "title": "End-to-End Goal-Driven Web Navigation",
    "authors": ["John Smith", "Jane Doe"],
    "submissionDate": "2016-05-20",
    "arxivId": "1602.02261",
    "categories": ["cs.AI"],
    "pdfUrl": "https://arxiv.org/pdf/1602.02261"
  },
  {
    "id": "3",
    "title": "InstructNav: Zero-shot System for Generic Instruction Navigation in Unexplored Environment",
    "authors": ["Alex Johnson", "Maria Garcia", "James Wilson"],
    "submissionDate": "2024-06-07",
    "arxivId": "2406.04882",
    "categories": ["cs.AI"],
    "pdfUrl": "https://arxiv.org/pdf/2406.04882"
  },
  {
    "id": "4",
    "title": "Dual-View Visual Contextualization for Web Navigation",
    "authors": ["Robert Brown", "Emily Davis"],
    "submissionDate": "2024-05-02",
    "arxivId": "2402.04476",
    "categories": ["cs.CV"],
    "pdfUrl": "https://arxiv.org/pdf/2402.04476"
  },
  {
    "id": "5",
    "title": "Neural Symbolic Integration for Web Navigation",
    "authors": ["Michael Chen", "Sarah Lee"],
    "submissionDate": "2024-07-15",
    "arxivId": "2407.12345",
    "categories": ["cs.AI"],
    "pdfUrl": "https://arxiv.org/pdf/2407.12345"
  }
];

// DOM Ready
document.addEventListener('DOMContentLoaded', () => {
  // Initialize the application
  initApp();
});

function initApp() {
  // Render category navigation
  renderCategoryNavigation();
  
  // Render papers list with default filter (all)
  renderPapersList(papersData);
  
  // Set up event listeners
  setupEventListeners();
}

function renderCategoryNavigation() {
  // Get unique categories from papers
  const categories = [...new Set(papersData.flatMap(paper => paper.categories))];
  
  const navContainer = document.getElementById('category-nav');
  if (!navContainer) return;
  
  // Create navigation items
  const navItems = categories.map(category => `
    <button class="nav-btn" data-category="${category}">
      ${category}
    </button>
  `).join('');
  
  navContainer.innerHTML = `
    <div class="nav-container">
      <button class="nav-btn active" data-category="all">All Papers</button>
      ${navItems}
    </div>
  `;
}

function renderPapersList(papers) {
  const papersContainer = document.getElementById('papers-list');
  if (!papersContainer) return;
  
  // Format papers for display
  const formattedPapers = papers.map(paper => {
    const dateObj = new Date(paper.submissionDate);
    const formattedDate = dateObj.toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric'
    });
    
    return `
      <div class="paper-card">
        <h3 class="paper-title">
          <a href="#" class="paper-link" data-id="${paper.id}">${paper.title}</a>
        </h3>
        <p class="paper-meta">
          <span class="submission-date">${formattedDate}</span>
          <span class="category-tag">${paper.categories[0]}</span>
        </p>
        <p class="paper-authors">${paper.authors.join(', ')}</p>
      </div>
    `;
  }).join('');
  
  papersContainer.innerHTML = formattedPapers;
}

function setupEventListeners() {
  // Category filtering
  document.querySelectorAll('.nav-btn').forEach(button => {
    button.addEventListener('click', (e) => {
      const category = e.target.dataset.category;
      
      // Update active button
      document.querySelectorAll('.nav-btn').forEach(btn => {
        btn.classList.remove('active');
      });
      e.target.classList.add('active');
      
      // Filter papers
      let filteredPapers = [];
      if (category === 'all') {
        filteredPapers = papersData;
      } else {
        filteredPapers = papersData.filter(paper => 
          paper.categories.includes(category)
        );
      }
      
      renderPapersList(filteredPapers);
    });
  });
  
  // Paper detail links
  document.addEventListener('click', (e) => {
    if (e.target.classList.contains('paper-link')) {
      e.preventDefault();
      const paperId = e.target.dataset.id;
      showPaperDetails(paperId);
    }
  });
}

function showPaperDetails(paperId) {
  const paper = papersData.find(p => p.id === paperId);
  if (!paper) return;
  
  // Create detail view
  const detailView = `
    <div class="paper-detail-view">
      <button class="back-btn">← Back to Papers</button>
      <div class="paper-detail-content">
        <h1 class="detail-title">${paper.title}</h1>
        <p class="detail-authors">${paper.authors.join(', ')}</p>
        <p class="detail-date">Submitted: ${paper.submissionDate}</p>
        <div class="detail-actions">
          <a href="${paper.pdfUrl}" target="_blank" class="btn-primary">View PDF</a>
        </div>
        <div class="citation-section">
          <h3>Cite this paper</h3>
          <div class="citation-formats">
            <div class="citation-format">
              <h4>BibTeX</h4>
              <pre id="bibtex-${paper.id}" class="citation-code">${generateBibtex(paper)}</pre>
              <button class="copy-btn" data-target="bibtex-${paper.id}">Copy</button>
            </div>
            <div class="citation-format">
              <h4>APA</h4>
              <pre id="apa-${paper.id}" class="citation-code">${generateAPA(paper)}</pre>
              <button class="copy-btn" data-target="apa-${paper.id}">Copy</button>
            </div>
          </div>
        </div>
      </div>
    </div>
  `;
  
  // Replace main content with detail view
  const mainContent = document.getElementById('main-content');
  if (mainContent) {
    mainContent.innerHTML = detailView;
    
    // Add back button functionality
    document.querySelector('.back-btn').addEventListener('click', () => {
      initApp();
    });
    
    // Add copy functionality
    document.querySelectorAll('.copy-btn').forEach(button => {
      button.addEventListener('click', (e) => {
        const targetId = e.target.dataset.target;
        const textToCopy = document.getElementById(targetId).textContent;
        
        navigator.clipboard.writeText(textToCopy).then(() => {
          const originalText = e.target.textContent;
          e.target.textContent = 'Copied!';
          setTimeout(() => {
            e.target.textContent = originalText;
          }, 2000);
        });
      });
    });
  }
}

function generateBibtex(paper) {
  const authors = paper.authors.map(author => author.split(' ').slice(0, -1).join(' ')).join(' and ');
  return `@article{${paper.arxivId.replace(/\./g, '')},
  author       = {${authors}},
  title        = {${paper.title}},
  year         = {${new Date(paper.submissionDate).getFullYear()}},
  eprint       = {${paper.arxivId}},
  archivePrefix = {arXiv},
  primaryClass = {${paper.categories[0].substring(3)}}
}`;
}

function generateAPA(paper) {
  const authors = paper.authors.map(author => {
    const parts = author.split(' ');
    return `${parts[parts.length - 1]}, ${parts.slice(0, -1).join(' ')}`;
  }).join(', ');
  
  const year = new Date(paper.submissionDate).getFullYear();
  return `${authors} (${year}). ${paper.title}. arXiv:${paper.arxivId}`;
}
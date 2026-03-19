const papers = [
  {
    id: "2401.00001",
    title: "Attention Is All You Need",
    authors: ["Vaswani, Ashish", "Shazeer, Noam", "Parmar, Niki"],
    affiliations: ["Google Research", "Google Research", "Google Research"],
    submissionDate: "2024-01-01T10:30:00Z",
    category: "cs.AI",
    abstract: "The dominant sequence transduction models are based on complex recurrent or convolutional neural networks that include an encoder and a decoder.",
    pdfUrl: "https://arxiv.org/pdf/2401.00001.pdf"
  },
  {
    id: "2401.00002",
    title: "BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding",
    authors: ["Devlin, Jacob", "Chang, Ming-Wei", "Lee, Kenton"],
    affiliations: ["Google AI", "Google AI", "Google AI"],
    submissionDate: "2024-01-01T11:45:00Z",
    category: "cs.CL",
    abstract: "We introduce a new language representation model called BERT, which stands for Bidirectional Encoder Representations from Transformers.",
    pdfUrl: "https://arxiv.org/pdf/2401.00002.pdf"
  },
  {
    id: "2401.00003",
    title: "Deep Residual Learning for Image Recognition",
    authors: ["He, Kaiming", "Zhang, Xiangyu", "Ren, Shaoqing"],
    affiliations: ["Microsoft Research", "Tsinghua University", "Microsoft Research"],
    submissionDate: "2024-01-01T12:15:00Z",
    category: "cs.CV",
    abstract: "Deeper neural networks are more difficult to train. We present a residual learning framework to ease the training of networks that are substantially deeper than those used previously.",
    pdfUrl: "https://arxiv.org/pdf/2401.00003.pdf"
  }
];

function loadPaperById(id) {
  return papers.find(paper => paper.id === id);
}

function formatDate(dateString) {
  const date = new Date(dateString);
  return date.toLocaleDateString('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit'
  });
}

function generateBibTeX(paper) {
  const authors = paper.authors.map(author => author.split(', ')[1] + ' ' + author.split(', ')[0]).join(' and ');
  return `@article{${paper.id.replace(/\./g, '')},
  title={${paper.title}},
  author={${authors}},
  year={${new Date(paper.submissionDate).getFullYear()}},
  eprint={${paper.id}},
  archivePrefix={arXiv}
}`;
}

function generateAPA(paper) {
  const authors = paper.authors.map(author => {
    const parts = author.split(', ');
    return parts[1] + ' ' + parts[0].substring(0, 1) + '.';
  }).join(', ');
  
  const year = new Date(paper.submissionDate).getFullYear();
  return `${authors} (${year}). ${paper.title}. arXiv:${paper.id}`;
}

function copyToClipboard(text) {
  if (navigator.clipboard && window.isSecureContext) {
    return navigator.clipboard.writeText(text);
  } else {
    const textArea = document.createElement("textarea");
    textArea.value = text;
    document.body.appendChild(textArea);
    textArea.select();
    try {
      document.execCommand('copy');
    } catch (err) {
      console.error('Failed to copy: ', err);
    }
    document.body.removeChild(textArea);
  }
}

document.addEventListener('DOMContentLoaded', function() {
  const urlParams = new URLSearchParams(window.location.search);
  const paperId = urlParams.get('id');
  
  if (!paperId) {
    console.error('No paper ID provided');
    return;
  }

  const paper = loadPaperById(paperId);
  if (!paper) {
    console.error(`Paper with ID ${paperId} not found`);
    return;
  }

  // Update paper details
  document.getElementById('paper-title').textContent = paper.title;
  document.getElementById('paper-category').textContent = `[${paper.category}]`;
  document.getElementById('paper-submission-date').textContent = formatDate(paper.submissionDate);
  document.getElementById('paper-abstract').textContent = paper.abstract;
  document.getElementById('pdf-link').href = paper.pdfUrl;

  // Update authors
  const authorsList = document.getElementById('authors-list');
  authorsList.innerHTML = '';
  paper.authors.forEach((author, index) => {
    const li = document.createElement('li');
    li.textContent = `${author} (${paper.affiliations[index]})`;
    authorsList.appendChild(li);
  });

  // Set up citation buttons
  const bibtexButton = document.getElementById('copy-bibtex');
  const apaButton = document.getElementById('copy-apa');

  bibtexButton.addEventListener('click', () => {
    const bibtex = generateBibTeX(paper);
    copyToClipboard(bibtex);
    bibtexButton.textContent = 'Copied!';
    setTimeout(() => {
      bibtexButton.textContent = 'Copy BibTeX';
    }, 2000);
  });

  apaButton.addEventListener('click', () => {
    const apa = generateAPA(paper);
    copyToClipboard(apa);
    apaButton.textContent = 'Copied!';
    setTimeout(() => {
      apaButton.textContent = 'Copy APA';
    }, 2000);
  });
});
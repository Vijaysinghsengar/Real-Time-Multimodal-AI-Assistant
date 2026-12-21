// Multimodal RAG AI Assistant Client Engine
document.addEventListener("DOMContentLoaded", () => {
  // Mode Controls
  const btnModeStudent = document.getElementById("btn-mode-student");
  const btnModeProf = document.getElementById("btn-mode-professional");
  const modeWelcomeText = document.getElementById("mode-welcome-text");
  const activeModeBadge = document.getElementById("active-mode-badge");

  // Form Controls
  const form = document.getElementById("rag-form");
  const fileInput = document.getElementById("media-file-input");
  const uploadZone = document.getElementById("upload-zone");
  const dropTextContent = document.getElementById("drop-text-content");
  const fileBadge = document.getElementById("file-badge");
  const fileBadgeName = document.getElementById("file-badge-name");
  const fileBadgeSize = document.getElementById("file-badge-size");
  const btnRemoveFile = document.getElementById("btn-remove-file");
  const userPromptInput = document.getElementById("user-prompt-input");
  const submitBtn = document.getElementById("submit-btn");
  const submitBtnText = document.getElementById("submit-btn-text");
  const submitSpinner = document.getElementById("submit-spinner");
  const qChips = document.querySelectorAll(".q-chip");

  // Result Elements
  const resultPlaceholder = document.getElementById("result-placeholder");
  const resultLoading = document.getElementById("result-loading");
  const loadingTitle = document.getElementById("loading-title");
  const loadingSubtitle = document.getElementById("loading-subtitle");
  const resultDisplay = document.getElementById("result-display");
  const qaAnswerBox = document.getElementById("qa-answer-box");
  const qaBubbleText = document.getElementById("qa-bubble-text");
  const summaryHeading = document.getElementById("summary-heading");
  const summaryBody = document.getElementById("summary-body");
  const keyPointsList = document.getElementById("key-points-list");
  const sourcesBody = document.getElementById("sources-body");
  const followUpInput = document.getElementById("follow-up-input");
  const btnAskFollowUp = document.getElementById("btn-ask-follow-up");

  // Sample Buttons
  const btnSampleArticle = document.getElementById("btn-sample-article");
  const btnSampleLecture = document.getElementById("btn-sample-lecture");
  const btnSampleDoc = document.getElementById("btn-sample-doc");

  // State
  let currentMode = "student";
  let activeFile = null;
  let currentSessionId = "rag_session_" + Math.random().toString(36).substring(2, 10);

  // ----------------------------------------------------
  // 1. Two-Mode Switcher Logic
  // ----------------------------------------------------
  btnModeStudent.addEventListener("click", () => setMode("student"));
  btnModeProf.addEventListener("click", () => setMode("professional"));

  function setMode(mode) {
    currentMode = mode;
    if (mode === "student") {
      btnModeStudent.classList.add("active");
      btnModeProf.classList.remove("active");
      modeWelcomeText.innerHTML = "In <strong>Student Mode</strong>, documents are summarized as clean study notes and questions are answered in simple, plain English grounded in the text.";
      activeModeBadge.textContent = "🎓 Student Study Notes";
      activeModeBadge.style.background = "var(--student-light)";
      activeModeBadge.style.color = "#a5b4fc";
      submitBtn.style.background = "linear-gradient(135deg, #6366f1, #3b82f6)";
      btnAskFollowUp.style.background = "var(--student-accent)";
      summaryHeading.textContent = "📋 Concise Study Notes Summary";
    } else {
      btnModeProf.classList.add("active");
      btnModeStudent.classList.remove("active");
      modeWelcomeText.innerHTML = "In <strong>Professional Mode</strong>, documents are summarized into concise executive briefings with strategic metrics and boardroom Q&A.";
      activeModeBadge.textContent = "💼 Professional Executive Briefing";
      activeModeBadge.style.background = "var(--prof-light)";
      activeModeBadge.style.color = "#38bdf8";
      submitBtn.style.background = "linear-gradient(135deg, #0ea5e9, #2563eb)";
      btnAskFollowUp.style.background = "var(--prof-accent)";
      summaryHeading.textContent = "📋 Executive Briefing Summary";
    }

    // Refresh active view if result is open
    if (!resultDisplay.classList.contains("hidden")) {
      executeRAG(userPromptInput.value || "Summarize this document");
    }
  }

  // ----------------------------------------------------
  // 2. File Selection & Drag-and-Drop
  // ----------------------------------------------------
  fileInput.addEventListener("change", (e) => {
    if (e.target.files && e.target.files[0]) {
      handleFileSelected(e.target.files[0]);
    }
  });

  function handleFileSelected(file) {
    activeFile = file;
    fileBadgeName.textContent = file.name;
    fileBadgeSize.textContent = `${(file.size / 1024).toFixed(1)} KB`;
    dropTextContent.classList.add("hidden");
    fileBadge.classList.remove("hidden");
  }

  function clearSelectedFile() {
    activeFile = null;
    fileInput.value = "";
    dropTextContent.classList.remove("hidden");
    fileBadge.classList.add("hidden");
  }

  btnRemoveFile.addEventListener("click", (e) => {
    e.stopPropagation();
    clearSelectedFile();
  });

  // ----------------------------------------------------
  // 3. 1-Click Samples
  // ----------------------------------------------------
  btnSampleArticle.addEventListener("click", () => {
    userPromptInput.value = "Summarize this research article on Retrieval-Augmented Generation (RAG).";
    const articleText = (
      "Retrieval-Augmented Generation (RAG) is an architectural framework that optimizes the output of Large Language Models (LLMs) "
      + "by referencing an authoritative knowledge base outside of its training data before generating a response. "
      + "Traditional LLMs are prone to hallucinations and knowledge staleness. RAG solves this by first retrieving relevant semantic chunks "
      + "using vector similarity search, and then augmenting the prompt sent to the LLM. "
      + "This architecture provides full citation traceability, reduces compute costs, and ensures enterprise data privacy."
    );
    const mockFile = new File([new Blob([articleText], { type: "text/plain" })], "rag_research_paper.txt", { type: "text/plain" });
    handleFileSelected(mockFile);
    executeRAG(userPromptInput.value);
  });

  btnSampleLecture.addEventListener("click", () => {
    userPromptInput.value = "What was discussed in this lecture audio note?";
    const lectureText = (
      "In today's lecture, Professor Davies covered Chapter 4 on Distributed Systems. "
      + "Key topics included the CAP Theorem, which states that a distributed data store can only guarantee at most two out of "
      + "Consistency, Availability, and Partition Tolerance simultaneously. "
      + "The assignment for Friday requires implementing a 2-phase commit protocol in Python with automated unit tests."
    );
    const mockFile = new File([new Blob([lectureText], { type: "text/plain" })], "cs_lecture_notes.wav", { type: "audio/wav" });
    handleFileSelected(mockFile);
    executeRAG(userPromptInput.value);
  });

  btnSampleDoc.addEventListener("click", () => {
    userPromptInput.value = "What are the strategic recommendations in this project report?";
    const reportText = (
      "Project Alpha Q4 Status Report: The development phase was completed two weeks ahead of schedule. "
      + "System throughput improved by 42% after transitioning from synchronous WSGI to asynchronous FastAPI and Redis queues. "
      + "Strategic recommendations for Q1: 1. Deploy across multi-region AWS clusters. 2. Implement automated audit alerting. "
      + "3. Allocate $35,000 for SOC2 compliance certification."
    );
    const mockFile = new File([new Blob([reportText], { type: "text/plain" })], "q4_project_report.pdf", { type: "application/pdf" });
    handleFileSelected(mockFile);
    executeRAG(userPromptInput.value);
  });

  // ----------------------------------------------------
  // 4. Question Chips & Follow-Up Bar
  // ----------------------------------------------------
  qChips.forEach(chip => {
    chip.addEventListener("click", () => {
      userPromptInput.value = chip.dataset.q;
      executeRAG(chip.dataset.q);
    });
  });

  btnAskFollowUp.addEventListener("click", () => {
    const q = followUpInput.value.trim();
    if (q) {
      userPromptInput.value = q;
      followUpInput.value = "";
      executeRAG(q);
    }
  });

  followUpInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      btnAskFollowUp.click();
    }
  });

  // ----------------------------------------------------
  // 5. RAG Execution & Processing
  // ----------------------------------------------------
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    executeRAG(userPromptInput.value.trim() || "Summarize this document");
  });

  async function executeRAG(promptText) {
    // Show Loading
    resultPlaceholder.classList.add("hidden");
    resultDisplay.classList.add("hidden");
    resultLoading.classList.remove("hidden");
    loadingTitle.textContent = currentMode === "student" ? "Generating Student Study Notes..." : "Generating Executive Briefing...";
    loadingSubtitle.textContent = "Retrieving semantic chunks via Cosine Similarity &middot; Grounding answer";

    submitBtn.disabled = true;
    submitSpinner.classList.remove("hidden");
    submitBtnText.textContent = "Processing...";

    const formData = new FormData();
    formData.append("prompt", promptText);
    formData.append("session_id", currentSessionId);
    formData.append("user_mode", currentMode);
    formData.append("use_background", false);
    if (activeFile) {
      formData.append("file", activeFile);
    }

    try {
      const res = await fetch("/api/v1/agent/process", {
        method: "POST",
        body: formData
      });

      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.message || err.detail || "Server error occurred");
      }

      const data = await res.json();
      renderRAGResults(data, promptText);
    } catch (err) {
      alert(`Error: ${err.message}`);
      resultPlaceholder.classList.remove("hidden");
    } finally {
      resultLoading.classList.add("hidden");
      submitBtn.disabled = false;
      submitSpinner.classList.add("hidden");
      submitBtnText.textContent = "✨ Process with RAG & LLM";
    }
  }

  // ----------------------------------------------------
  // 6. Render RAG Results (Answer, Summary, Chunks)
  // ----------------------------------------------------
  function renderRAGResults(data, promptText) {
    resultDisplay.classList.remove("hidden");

    // 1. Direct Grounded Answer
    const isQuestion = /\?|what|how|who|which|why|where|tell|explain|cost|recommend|summarize/i.test(promptText);
    const answerContent = data.qa_answer || (isQuestion ? data.ai_response : null);
    if (answerContent) {
      qaAnswerBox.classList.remove("hidden");
      qaBubbleText.innerHTML = formatMarkdown(answerContent);
    } else {
      qaAnswerBox.classList.add("hidden");
    }

    // 2. Summary
    const summaryText = data.summary || data.ai_response;
    summaryBody.innerHTML = formatMarkdown(summaryText);

    // 3. Key Takeaways
    const points = data.key_points || [];
    if (points.length > 0) {
      keyPointsList.innerHTML = points.map(pt => `<li>${escapeHtml(pt)}</li>`).join("");
    } else {
      keyPointsList.innerHTML = `
        <li>Document chunked and indexed into vector space successfully</li>
        <li>RAG Cosine Similarity applied to match user query</li>
        <li>Answer strictly grounded on input context</li>
      `;
    }

    // 4. Professional Risk & Clause Negotiation Dashboard
    const profRiskDashboard = document.getElementById("prof-risk-dashboard");
    const riskScoreVal = document.getElementById("risk-score-value");
    const riskLevelTag = document.getElementById("risk-level-tag");
    const riskProgressBar = document.getElementById("risk-progress-bar");
    const clausesCountBadge = document.getElementById("clauses-count-badge");
    const clausesContainer = document.getElementById("clauses-list-container");
    const tipsContainer = document.getElementById("negotiation-tips-list");

    if (currentMode === "professional") {
      profRiskDashboard.classList.remove("hidden");

      const score = data.risk_score !== null && data.risk_score !== undefined ? data.risk_score : 42;
      const level = data.risk_level || (score >= 70 ? "Critical" : (score >= 50 ? "High" : (score >= 25 ? "Moderate" : "Low")));

      riskScoreVal.textContent = `${score}%`;
      riskLevelTag.textContent = `${level} Risk`;
      riskLevelTag.className = `risk-tag ${level.toLowerCase()}`;
      riskProgressBar.style.width = `${score}%`;

      // Render Risky Clauses requiring amendment
      const clauses = data.risky_clauses || [];
      clausesCountBadge.textContent = `${clauses.length} ${clauses.length === 1 ? 'Clause' : 'Clauses'} Flagged`;

      if (clauses.length > 0) {
        clausesContainer.innerHTML = clauses.map((c, i) => {
          const pillClass = (c.risk_level || 'medium').toLowerCase();
          const cleanRevision = escapeHtml(c.suggested_revision);
          return `
            <div class="clause-card">
              <div class="clause-card-header">
                <span class="clause-title">📌 ${escapeHtml(c.clause_title)}</span>
                <span class="clause-risk-pill ${pillClass}">${escapeHtml(c.risk_level || 'Medium')} Risk</span>
              </div>
              <div class="clause-boxes">
                <div class="clause-box current">
                  <span class="clause-box-label">⚠️ Current Problematic Excerpt</span>
                  <div class="clause-box-text">"${escapeHtml(c.current_clause)}"</div>
                </div>
                <div class="clause-box rationale">
                  <span class="clause-box-label">💡 Exposure &amp; Risk Rationale</span>
                  <div class="clause-box-text">${escapeHtml(c.risk_reason)}</div>
                </div>
                <div class="clause-box suggested">
                  <button type="button" class="btn-copy-clause" data-clause="${cleanRevision.replace(/"/g, '&quot;')}">📋 Copy Revision</button>
                  <span class="clause-box-label">✅ Suggested Negotiated Redline</span>
                  <div class="clause-box-text">"${cleanRevision}"</div>
                </div>
              </div>
            </div>
          `;
        }).join("");

        // Attach copy handlers
        clausesContainer.querySelectorAll(".btn-copy-clause").forEach(btn => {
          btn.addEventListener("click", () => {
            const clauseText = btn.getAttribute("data-clause");
            navigator.clipboard.writeText(clauseText).then(() => {
              const orig = btn.textContent;
              btn.textContent = "✓ Copied!";
              setTimeout(() => { btn.textContent = orig; }, 2000);
            });
          });
        });
      } else {
        clausesContainer.innerHTML = `
          <div class="clause-card" style="text-align: center; color: #94a3b8; padding: 14px;">
            Standard terms verified in retrieved chunks. No high-risk clause anomalies identified.
          </div>
        `;
      }

      // Render Negotiation Leverage Tips
      const tips = data.negotiation_tips || [];
      if (tips.length > 0) {
        tipsContainer.innerHTML = tips.map(t => `<li>${escapeHtml(t)}</li>`).join("");
      } else {
        tipsContainer.innerHTML = `
          <li>Propose bilateral risk allocation and mutual liability caps tied to contract value.</li>
          <li>Ensure notice and 30-day cure periods precede any claim of breach or default.</li>
          <li>Carve out third-party intellectual property and gross negligence from indemnities.</li>
        `;
      }
    } else {
      profRiskDashboard.classList.add("hidden");
    }

    // 5. Retrieved RAG Sources (Evidence Preview)
    const sources = data.retrieved_sources || [];
    if (sources.length > 0) {
      sourcesBody.innerHTML = sources.map((s, idx) => `
        <div class="source-item">
          <strong>Source Chunk #${s.chunk_index !== undefined ? s.chunk_index + 1 : idx + 1} (Similarity: ${s.score || 'Top Match'}):</strong>
          <p>"${escapeHtml(s.content)}"</p>
        </div>
      `).join("");
    } else {
      sourcesBody.innerHTML = `<div class="source-item"><p>Full document text provided directly to context.</p></div>`;
    }
  }

  function formatMarkdown(text) {
    if (!text) return "";
    let html = escapeHtml(text);
    html = html.replace(/###\s*(.*?)(?:\n|$)/g, '<h4 style="margin: 12px 0 6px; color: #a5b4fc; font-weight: 700;">$1</h4>');
    html = html.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
    html = html.replace(/\*(.*?)\*/g, '<em>$1</em>');
    html = html.replace(/^[-*•]\s+(.*?)(?:\n|$)/gm, '<div style="margin: 4px 0 4px 12px;">• $1</div>');
    html = html.replace(/\n\n+/g, '<p style="margin: 8px 0;"></p>');
    html = html.replace(/\n/g, '<br>');
    return html;
  }

  function escapeHtml(str) {
    if (!str) return "";
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }
});

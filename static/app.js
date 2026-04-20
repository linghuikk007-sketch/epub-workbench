const state = {
  sessionId: null,
  mode: "raw",
  book: null,
  activeChapter: null,
};

const uploadForm = document.querySelector("#upload-form");
const fileInput = document.querySelector("#file-input");
const statusNode = document.querySelector("#status");
const chapterList = document.querySelector("#chapter-list");
const chapterTitle = document.querySelector("#chapter-title");
const chapterMeta = document.querySelector("#chapter-meta");
const chapterContent = document.querySelector("#chapter-content");
const bookTitle = document.querySelector("#book-title");
const bookAuthor = document.querySelector("#book-author");
const bookStats = document.querySelector("#book-stats");
const downloadActions = document.querySelector("#download-actions");

document.querySelectorAll("input[name='mode']").forEach((radio) => {
  radio.addEventListener("change", async (event) => {
    state.mode = event.target.value;
    syncDownloadLinks();
    if (state.sessionId && state.activeChapter !== null) {
      await loadChapter(state.activeChapter);
    }
  });
});

uploadForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!fileInput.files.length) {
    setStatus("Please choose an EPUB file first.", true);
    return;
  }

  const formData = new FormData();
  formData.append("file", fileInput.files[0]);
  setStatus("Parsing EPUB. This may take a moment for larger books.");

  try {
    const response = await fetch("/api/books", { method: "POST", body: formData });
    const payload = await response.json();
    if (!response.ok) {
      throw new Error(payload.error || "Upload failed.");
    }
    state.sessionId = payload.session_id;
    state.book = payload;
    renderBook(payload);
    syncDownloadLinks();
    downloadActions.hidden = false;
    setStatus(`Parsed ${payload.chapter_count} chapter files successfully.`);
    if (payload.chapters.length) {
      await loadChapter(payload.chapters[0].index);
    }
  } catch (error) {
    setStatus(error.message, true);
  }
});

function renderBook(book) {
  bookTitle.textContent = book.title || "Untitled Book";
  bookAuthor.textContent = book.creator ? `Author: ${book.creator}` : "";
  const wordCount = state.mode === "raw" ? book.stats.raw_words : book.stats.clean_words;
  bookStats.textContent = `${book.chapter_count} chapters, ${wordCount.toLocaleString()} words, ${book.stats.images} images`;

  chapterList.innerHTML = "";
  book.chapters.forEach((chapter) => {
    const item = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.chapterIndex = String(chapter.index);
    button.textContent = chapter.title;
    button.addEventListener("click", async () => {
      await loadChapter(chapter.index);
    });
    item.appendChild(button);
    chapterList.appendChild(item);
  });
}

async function loadChapter(chapterIndex) {
  if (!state.sessionId) {
    return;
  }
  setStatus(`Loading chapter ${chapterIndex + 1} in ${state.mode} mode.`);
  const response = await fetch(`/api/books/${state.sessionId}/chapters/${chapterIndex}?mode=${state.mode}`);
  const payload = await response.json();
  if (!response.ok) {
    setStatus(payload.error || "Failed to load chapter.", true);
    return;
  }

  state.activeChapter = chapterIndex;
  chapterTitle.textContent = payload.title;
  chapterMeta.textContent = `${payload.word_count.toLocaleString()} words, ${payload.paragraph_count} paragraphs, ${payload.image_count} images`;
  chapterContent.textContent = payload.text || "(This chapter has no extractable text.)";
  updateChapterSelection();
  setStatus(`Showing “${payload.title}” in ${state.mode} mode.`);
}

function updateChapterSelection() {
  chapterList.querySelectorAll("button").forEach((button) => {
    button.classList.toggle("active", Number(button.dataset.chapterIndex) === state.activeChapter);
  });
  if (state.book) {
    const wordCount = state.mode === "raw" ? state.book.stats.raw_words : state.book.stats.clean_words;
    bookStats.textContent = `${state.book.chapter_count} chapters, ${wordCount.toLocaleString()} words, ${state.book.stats.images} images`;
  }
}

function syncDownloadLinks() {
  if (!state.sessionId) {
    return;
  }
  document.querySelector("#download-md").href = `/download/${state.sessionId}.md?mode=${state.mode}`;
  document.querySelector("#download-txt").href = `/download/${state.sessionId}.txt?mode=${state.mode}`;
  document.querySelector("#download-json").href = `/download/${state.sessionId}.json?mode=${state.mode}`;
}

function setStatus(message, isError = false) {
  statusNode.textContent = message;
  statusNode.style.color = isError ? "#8d1f1f" : "";
}

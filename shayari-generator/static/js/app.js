const moodGrid = document.querySelector("#moodGrid");
const customMoodInput = document.querySelector("#customMood");
const keywordsInput = document.querySelector("#keywords");
const languageStyle = document.querySelector("#languageStyle");
const generateBtn = document.querySelector("#generateBtn");
const anotherBtn = document.querySelector("#anotherBtn");
const copyBtn = document.querySelector("#copyBtn");
const speakBtn = document.querySelector("#speakBtn");
const downloadBtn = document.querySelector("#downloadBtn");
const resetBtn = document.querySelector("#resetBtn");
const resultCard = document.querySelector("#resultCard");
const shayariText = document.querySelector("#shayariText");
const resultMood = document.querySelector("#resultMood");
const errorMessage = document.querySelector("#errorMessage");
const copyStatus = document.querySelector("#copyStatus");
const keywordCount = document.querySelector("#keywordCount");
const historyList = document.querySelector("#historyList");
const historyCount = document.querySelector("#historyCount");
const historyPanel = document.querySelector("#historyPanel");
const historyToggle = document.querySelector("#historyToggle");
const logoutBtn = document.querySelector("#logoutBtn");

let selectedMood = "Sad";

const moodEmojiMap = {
  sad: "🥀",
  romantic: "❤️",
  happy: "😊",
  motivational: "🔥",
  nostalgic: "🕰️",
  angry: "😤",
  heartbroken: "💔",
  friendship: "🤝",
};

const moodLineEmojiMap = {
  sad: ["💔", "🥀", "😔", "🌧️"],
  romantic: ["❤️", "🌹", "✨", "💞"],
  happy: ["😊", "🌸", "☀️", "🎉"],
  motivational: ["🔥", "💪", "🌟", "🏆"],
  nostalgic: ["📜", "🍂", "🕰️", "🌙"],
  angry: ["🔥", "⚡", "😤", "💥"],
  heartbroken: ["💔", "🥀", "😢", "🌧️"],
  friendship: ["🤝", "💫", "😊", "🌻"],
};

function getMoodEmoji(mood) {
  const normalizedMood = String(mood || "").trim().toLowerCase();

  if (moodEmojiMap[normalizedMood]) {
    return moodEmojiMap[normalizedMood];
  }

  if (normalizedMood.includes("love") || normalizedMood.includes("ishq") || normalizedMood.includes("pyaar")) {
    return "❤️";
  }

  if (normalizedMood.includes("sad") || normalizedMood.includes("tanhai") || normalizedMood.includes("lonely")) {
    return "🥀";
  }

  if (normalizedMood.includes("hope") || normalizedMood.includes("motiv")) {
    return "✨";
  }

  if (normalizedMood.includes("peace") || normalizedMood.includes("calm")) {
    return "🌙";
  }

  return "✨";
}

function getMoodLineEmojis(mood) {
  const normalizedMood = String(mood || "").trim().toLowerCase();

  if (moodLineEmojiMap[normalizedMood]) {
    return moodLineEmojiMap[normalizedMood];
  }

  if (normalizedMood.includes("love") || normalizedMood.includes("ishq") || normalizedMood.includes("pyaar")) {
    return moodLineEmojiMap.romantic;
  }

  if (normalizedMood.includes("sad") || normalizedMood.includes("tanhai") || normalizedMood.includes("lonely")) {
    return moodLineEmojiMap.sad;
  }

  if (normalizedMood.includes("hope") || normalizedMood.includes("motiv")) {
    return moodLineEmojiMap.motivational;
  }

  if (normalizedMood.includes("peace") || normalizedMood.includes("calm")) {
    return ["🌙", "🕊️", "✨", "🌿"];
  }

  return ["✨", "🌙", "💫", "🖋️"];
}

function lineEndsWithEmoji(line) {
  return /[\p{Extended_Pictographic}\uFE0F]\s*$/u.test(line);
}

function addLineEndEmojis(shayari, mood) {
  const emojis = getMoodLineEmojis(mood);

  return String(shayari || "")
    .split("\n")
    .map((line, index) => {
      const cleanLine = line.trimEnd();
      if (!cleanLine || lineEndsWithEmoji(cleanLine)) {
        return cleanLine;
      }
      return `${cleanLine} ${emojis[index % emojis.length]}`;
    })
    .join("\n");
}

function setLoading(isLoading) {
  generateBtn.disabled = isLoading;
  generateBtn.classList.toggle("loading", isLoading);
  generateBtn.querySelector(".button-label").textContent = isLoading
    ? "Composing..."
    : "Generate Shayari";
}

function showError(message) {
  errorMessage.textContent = message;
}

function clearError() {
  errorMessage.textContent = "";
}

function getMood() {
  return customMoodInput.value.trim() || selectedMood;
}

function updateKeywordCount() {
  keywordCount.textContent = `${keywordsInput.value.length} / ${keywordsInput.maxLength}`;
}

function renderResult(data) {
  const emoji = getMoodEmoji(data.mood);
  shayariText.textContent = addLineEndEmojis(data.shayari, data.mood);
  resultMood.textContent = `${emoji} ${data.mood} Shayari`;
  resultCard.dataset.language = languageStyle.value;
  resultCard.classList.remove("hidden");
  resultCard.style.animation = "none";
  resultCard.offsetHeight;
  resultCard.style.animation = "";
  copyStatus.textContent = "";
}

function formatDate(value) {
  return new Intl.DateTimeFormat(undefined, {
    hour: "2-digit",
    minute: "2-digit",
    month: "short",
    day: "numeric",
  }).format(new Date(value));
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function renderHistory(items) {
  historyCount.textContent = items.length;

  if (!items.length) {
    historyList.innerHTML = '<p class="empty-state">Generated shayaris will appear here.</p>';
    return;
  }

  historyList.innerHTML = items
    .map(
      (item) => `
        <article class="history-item">
          <strong>${getMoodEmoji(item.mood)} ${escapeHtml(item.mood)} &middot; ${formatDate(item.timestamp)}</strong>
          <p>${escapeHtml(addLineEndEmojis(item.shayari, item.mood))}</p>
        </article>
      `
    )
    .join("");
}

async function loadHistory() {
  try {
    const response = await fetch("/api/history");
    if (response.status === 401) {
      window.location.href = "/login";
      return;
    }
    if (!response.ok) {
      throw new Error("History could not be loaded.");
    }
    const items = await response.json();
    renderHistory(items);
  } catch {
    renderHistory([]);
  }
}

async function generateShayari() {
  clearError();
  copyStatus.textContent = "";

  const mood = getMood();
  if (!mood) {
    showError("Please choose or type a mood first.");
    return;
  }

  setLoading(true);

  try {
    const response = await fetch("/api/generate-shayari", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        mood,
        keywords: keywordsInput.value.trim() || null,
        language_style: languageStyle.value,
      }),
    });

    if (response.status === 401) {
      window.location.href = "/login";
      return;
    }

    const data = await response.json().catch(() => ({}));

    if (!response.ok) {
      throw new Error(data.detail || "Shayari could not be generated right now.");
    }

    renderResult(data);
    await loadHistory();
  } catch (error) {
    showError(error.message || "Something went wrong. Please try again.");
  } finally {
    setLoading(false);
  }
}

function resetComposer() {
  selectedMood = "Sad";
  customMoodInput.value = "";
  keywordsInput.value = "";
  languageStyle.value = "hindi";
  document.querySelectorAll(".mood-chip").forEach((item) => {
    item.classList.toggle("active", item.dataset.mood === selectedMood);
  });
  updateKeywordCount();
  clearError();
  copyStatus.textContent = "";
}

function addMoodEmojisToChips() {
  document.querySelectorAll(".mood-chip").forEach((chip) => {
    const mood = chip.dataset.mood;
    chip.textContent = `${getMoodEmoji(mood)} ${mood}`;
  });
}

moodGrid.addEventListener("click", (event) => {
  const chip = event.target.closest(".mood-chip");
  if (!chip) {
    return;
  }

  selectedMood = chip.dataset.mood;
  document.querySelectorAll(".mood-chip").forEach((item) => {
    item.classList.toggle("active", item === chip);
  });
  customMoodInput.value = "";
});

customMoodInput.addEventListener("input", () => {
  if (customMoodInput.value.trim()) {
    document.querySelectorAll(".mood-chip").forEach((item) => item.classList.remove("active"));
  } else {
    const activeChip = document.querySelector(`[data-mood="${selectedMood}"]`);
    if (activeChip) {
      activeChip.classList.add("active");
    }
  }
});

generateBtn.addEventListener("click", generateShayari);
anotherBtn.addEventListener("click", generateShayari);
resetBtn.addEventListener("click", resetComposer);
keywordsInput.addEventListener("input", updateKeywordCount);

copyBtn.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(shayariText.textContent);
    copyStatus.textContent = "Copied.";
  } catch {
    copyStatus.textContent = "Copy failed. Please select the text manually.";
  }
});

speakBtn.addEventListener("click", () => {
  if (!("speechSynthesis" in window)) {
    copyStatus.textContent = "Read aloud is not available in this browser.";
    return;
  }

  window.speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(shayariText.textContent);
  utterance.lang = languageStyle.value === "urdu" ? "ur-PK" : "hi-IN";
  window.speechSynthesis.speak(utterance);
  copyStatus.textContent = "Reading.";
});

downloadBtn.addEventListener("click", () => {
  const blob = new Blob([shayariText.textContent], { type: "text/plain;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `shayari-${Date.now()}.txt`;
  link.click();
  URL.revokeObjectURL(url);
  copyStatus.textContent = "Downloaded.";
});

historyToggle.addEventListener("click", () => {
  const collapsed = historyPanel.classList.toggle("collapsed");
  historyToggle.setAttribute("aria-expanded", String(!collapsed));
});

logoutBtn.addEventListener("click", async () => {
  try {
    await fetch("/api/auth/logout", { method: "POST" });
  } finally {
    window.location.href = "/login";
  }
});

loadHistory();
addMoodEmojisToChips();
updateKeywordCount();

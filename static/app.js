const state = {
  memories: [],
  activeView: "home",
  selectedMemoryId: null,
  apiOnline: false,
  chatBusy: false,
  isRecording: false,
  recognition: null,
  recordBaseText: "",
  recordFinalText: "",
  recordStartedAt: 0,
  recordTimerId: null,
  sampleIndex: 0,
  toastTimer: null,
  memoir: null,
  memoirBusy: false,
};

const TOKEN_KEY = "memoir_api_token";
const API_LIMIT = 100;

const els = {
  main: document.querySelector("#main"),
  todayLabel: document.querySelector("#today-label"),
  heroCard: document.querySelector("#hero-card"),
  memoryCount: document.querySelector("#memory-count"),
  timeline: document.querySelector("#timeline"),
  recordButton: document.querySelector("#record-button"),
  voiceStage: document.querySelector("#voice-stage"),
  recordHint: document.querySelector("#record-hint"),
  recordTimer: document.querySelector("#record-timer"),
  transcript: document.querySelector("#transcript"),
  memoryDate: document.querySelector("#memory-date"),
  memoryTitle: document.querySelector("#memory-title"),
  memoryPeople: document.querySelector("#memory-people"),
  memoryPlaces: document.querySelector("#memory-places"),
  memoryTags: document.querySelector("#memory-tags"),
  memoryVisibility: document.querySelector("#memory-visibility"),
  saveMemory: document.querySelector("#save-memory"),
  chatMessages: document.querySelector("#chat-messages"),
  chatForm: document.querySelector("#chat-form"),
  chatInput: document.querySelector("#chat-input"),
  apiStatus: document.querySelector("#api-status"),
  statMemories: document.querySelector("#stat-memories"),
  statPeople: document.querySelector("#stat-people"),
  statYears: document.querySelector("#stat-years"),
  tokenInput: document.querySelector("#token-input"),
  memoirContent: document.querySelector("#memoir-content"),
  refreshMemoir: document.querySelector("#refresh-memoir"),
  detailBackdrop: document.querySelector("#detail-backdrop"),
  detailContent: document.querySelector("#detail-content"),
  closeDetail: document.querySelector("#close-detail"),
  toast: document.querySelector("#toast"),
};

let heroArtMarkup = "";
let heroPlaceholderMarkup = "";

const demoMemories = [
  {
    client_event_id: "demo-train-to-beijing",
    occurred_at: "1998-06-01",
    title: "第一次坐火车",
    transcript:
      "妈妈带我去北京。绿皮火车开了一整夜，我在车上吃了两个茶叶蛋，醒来时窗外全是金色的麦田。",
    people: ["妈妈"],
    places: ["北京"],
    tags: ["旅行", "第一次"],
    importance: 0.9,
    source: "demo",
  },
  {
    client_event_id: "demo-osmanthus-cake",
    occurred_at: "1988-04-02",
    title: "外婆的桂花糕",
    transcript:
      "外婆年轻时在苏州当老师。每年秋天，她都会把新摘的桂花拌进糯米粉里，蒸一笼甜甜的桂花糕。",
    people: ["外婆"],
    places: ["苏州"],
    tags: ["家人", "食物"],
    importance: 0.86,
    source: "demo",
  },
  {
    client_event_id: "demo-first-school-day",
    occurred_at: "2001-09-01",
    title: "开学第一天",
    transcript:
      "爸爸送我去学校，路上给我买了一杯热豆浆。他站在校门口挥了很久的手，我走进教室时还能看见他。",
    people: ["爸爸"],
    places: ["学校"],
    tags: ["家人", "上学"],
    importance: 0.78,
    source: "demo",
  },
];

const sampleRecords = [
  {
    title: "雨后的桂花香",
    transcript:
      "小时候住在外婆家，雨后院子里全是桂花的味道。外婆会拿竹竿轻轻敲树枝，让我在下面举着旧床单接花。",
    people: "外婆",
    places: "外婆家的院子",
    tags: "桂花、秋天、家人",
  },
  {
    title: "一碗热豆浆",
    transcript:
      "冬天上学前，爸爸总会绕路去街角买一杯热豆浆。他把杯子塞进我手里，说路上慢一点，到了学校再喝。",
    people: "爸爸",
    places: "街角早餐铺",
    tags: "冬天、早餐、家人",
  },
  {
    title: "第一次看见海",
    transcript:
      "那年夏天，我们坐了很久的车才到海边。我赤脚踩在沙子上，觉得海水比想象中更凉，也更亮。",
    people: "",
    places: "海边",
    tags: "夏天、旅行、第一次",
  },
];

function $(selector) {
  return document.querySelector(selector);
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) => {
    const entities = {
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    };
    return entities[character];
  });
}

function localDateValue(date = new Date()) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function dateParts(value) {
  const match = String(value || "").match(/^(\d{4})-(\d{2})-(\d{2})/);
  if (match) {
    return { year: match[1], month: match[2], day: match[3] };
  }
  const parsed = new Date(value);
  if (!Number.isNaN(parsed.getTime())) {
    return {
      year: String(parsed.getFullYear()),
      month: String(parsed.getMonth() + 1).padStart(2, "0"),
      day: String(parsed.getDate()).padStart(2, "0"),
    };
  }
  return { year: "未知", month: "--", day: "--" };
}

function formatDate(value) {
  const { year, month, day } = dateParts(value);
  const numericMonth = Number(month);
  const numericDay = Number(day);
  if (!Number.isFinite(numericMonth) || !Number.isFinite(numericDay)) {
    return "时间未标注";
  }
  return `${year}年${numericMonth}月${numericDay}日`;
}

function formatShortDate(value) {
  const { month, day } = dateParts(value);
  return `${month}.${day}`;
}

function splitList(value) {
  return String(value || "")
    .split(/[、,，\n]/)
    .map((item) => item.trim())
    .filter(Boolean);
}

function nowTime() {
  return new Intl.DateTimeFormat("zh-CN", {
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date());
}

async function api(path, options = {}) {
  const headers = new Headers(options.headers || {});
  if (options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const token = localStorage.getItem(TOKEN_KEY);
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(path, { ...options, headers });
  let payload = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }
  if (!response.ok) {
    const error = new Error(payload?.error || `请求失败（${response.status}）`);
    error.status = response.status;
    error.payload = payload;
    throw error;
  }
  return payload;
}

function setApiStatus(online, label) {
  state.apiOnline = online;
  els.apiStatus.textContent = label || (online ? "已连接" : "未连接");
  els.apiStatus.classList.toggle("is-offline", !online);
}

function showToast(message) {
  if (state.toastTimer) {
    clearTimeout(state.toastTimer);
  }
  els.toast.textContent = message;
  els.toast.classList.add("is-visible");
  state.toastTimer = setTimeout(() => {
    els.toast.classList.remove("is-visible");
  }, 2800);
}

async function loadMemories() {
  setApiStatus(false, "连接中");
  try {
    const payload = await api(`/v1/memories?limit=${API_LIMIT}`);
    state.memories = Array.isArray(payload?.memories) ? payload.memories : [];
    setApiStatus(true);
    renderAll();
  } catch (error) {
    state.memories = [];
    setApiStatus(false, error.status === 401 ? "需要令牌" : "未连接");
    renderAll();
    if (error.status === 401) {
      showToast("服务要求访问令牌，请到“我的”页面填写");
    } else if (error instanceof TypeError) {
      showToast("连不上本机服务，请先启动 Python 服务");
    } else {
      showToast(error.message);
    }
  }
}

function renderAll() {
  renderHero();
  renderTimeline();
  renderProfileStats();
}

function renderHero() {
  const memory = state.memories[0];
  if (!memory) {
    els.heroCard.classList.add("hero-placeholder");
    els.heroCard.removeAttribute("data-memory-id");
    els.heroCard.removeAttribute("role");
    els.heroCard.tabIndex = -1;
    els.heroCard.innerHTML = heroPlaceholderMarkup;
    return;
  }

  const { year, month } = dateParts(memory.occurred_at);
  const tags = [
    ...(memory.tags || []),
    ...(memory.people || []),
    ...(memory.places || []),
  ].slice(0, 3);
  els.heroCard.classList.remove("hero-placeholder");
  els.heroCard.dataset.memoryId = memory.id;
  els.heroCard.setAttribute("role", "button");
  els.heroCard.tabIndex = 0;
  els.heroCard.setAttribute(
    "aria-label",
    `打开回忆：${memory.title}`,
  );
  els.heroCard.innerHTML = `
    <div class="hero-content">
      <span class="hero-kicker">LATEST MEMORY · ${escapeHtml(formatShortDate(memory.occurred_at))}</span>
      <div class="hero-date"><strong>${escapeHtml(month)}</strong><span>${escapeHtml(year)}</span></div>
      <h2>${escapeHtml(memory.title)}</h2>
      <p>${escapeHtml(memory.summary)}</p>
      <div class="hero-meta">
        ${tags.map((tag) => `<span>${escapeHtml(tag)}</span>`).join("")}
      </div>
      <span class="hero-open">
        翻看这段时光
        <svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-arrow"></use></svg>
      </span>
    </div>
    ${heroArtMarkup}
  `;
}

function renderTimeline() {
  els.memoryCount.textContent = `${state.memories.length} 段回忆`;
  if (!state.memories.length) {
    els.timeline.innerHTML = `
      <div class="empty-state" id="empty-state">
        <span class="empty-mark">✦</span>
        <h3>时光还没有留下痕迹</h3>
        <p>先放一段示例回忆，看看小鹿会怎样把它们串起来。</p>
        <div class="empty-actions">
          <button class="primary-button small" id="seed-demo" type="button">放入示例回忆</button>
          <button class="text-button" type="button" data-view-target="record">自己写一段</button>
        </div>
      </div>
    `;
    return;
  }

  const groups = new Map();
  for (const memory of state.memories) {
    const year = dateParts(memory.occurred_at).year;
    if (!groups.has(year)) {
      groups.set(year, []);
    }
    groups.get(year).push(memory);
  }

  els.timeline.innerHTML = [...groups.entries()]
    .map(
      ([year, memories]) => `
        <div class="timeline-group">
          <h3 class="timeline-year">${escapeHtml(year)}</h3>
          ${memories.map(memoryCardMarkup).join("")}
        </div>
      `,
    )
    .join("");
}

function memoryCardMarkup(memory) {
  const primaryTag = memory.tags?.[0] || "回忆";
  const meta = [
    memory.people?.[0],
    memory.places?.[0],
  ].filter(Boolean);
  return `
    <button class="memory-card" type="button" data-memory-id="${escapeHtml(memory.id)}">
      <div class="memory-card-top">
        <span class="memory-date">${escapeHtml(formatShortDate(memory.occurred_at))}</span>
        <span class="memory-tag">${escapeHtml(primaryTag)}</span>
      </div>
      <h3>${escapeHtml(memory.title)}</h3>
      <p>${escapeHtml(memory.summary)}</p>
      <div class="memory-meta">
        ${meta.map((item) => `<span>${escapeHtml(item)}</span>`).join('<span class="dot"></span>')}
        ${meta.length ? '<span class="dot"></span>' : ""}
        <span>${escapeHtml(visibilityLabel(memory.visibility))}</span>
      </div>
    </button>
  `;
}

function renderProfileStats() {
  const memories = state.memories;
  const people = new Set(memories.flatMap((memory) => memory.people || []));
  const years = new Set(
    memories.map((memory) => dateParts(memory.occurred_at).year).filter(Boolean),
  );
  els.statMemories.textContent = String(memories.length);
  els.statPeople.textContent = String(people.size);
  els.statYears.textContent = String(years.size);
}

async function loadMemoir() {
  if (state.memoirBusy) {
    return;
  }
  state.memoirBusy = true;
  if (els.memoirContent) {
    els.memoirContent.innerHTML = `
      <div class="memoir-loading">
        <span class="loading-spark">✦</span>
        正在把散落的时光整理成章节…
      </div>
    `;
  }
  try {
    const memoir = await api("/v1/memoir?limit=100");
    state.memoir = memoir;
    renderMemoir(memoir);
  } catch (error) {
    state.memoir = null;
    if (els.memoirContent) {
      els.memoirContent.innerHTML = `
        <div class="empty-state">
          <span class="empty-mark">!</span>
          <h3>暂时整理不了</h3>
          <p>${escapeHtml(error.message)}</p>
        </div>
      `;
    }
  } finally {
    state.memoirBusy = false;
  }
}

function renderMemoir(memoir) {
  if (!els.memoirContent) {
    return;
  }
  if (!memoir.chapters.length) {
    els.memoirContent.innerHTML = `
      <div class="empty-state">
        <span class="empty-mark">书</span>
        <h3>回忆录还在等材料</h3>
        <p>先去和小鹿说几段故事，再回来把它们整理成章节。</p>
        <div class="empty-actions">
          <button class="primary-button small" type="button" data-view-target="chat">去聊聊</button>
        </div>
      </div>
    `;
    return;
  }
  const chapters = memoir.chapters
    .map(
      (chapter, index) => `
        <article class="chapter-card">
          <div class="chapter-mark">CHAPTER ${String(index + 1).padStart(2, "0")}</div>
          <h2>${escapeHtml(chapter.title)}</h2>
          <p class="chapter-summary">${escapeHtml(chapter.summary)}</p>
          <div class="chapter-entries">
            ${chapter.entries
              .map(
                (entry) => `
                  <button class="chapter-entry" type="button" data-source-id="${escapeHtml(entry.memory_id)}">
                    <span class="entry-citation">${escapeHtml(entry.citation)}</span>
                    <span class="entry-copy">
                      <strong>${escapeHtml(entry.title)}</strong>
                      <small>${escapeHtml(formatDate(entry.occurred_at))}${entry.people.length ? ` · ${escapeHtml(entry.people.join("、"))}` : ""}</small>
                      <span>${escapeHtml(entry.quote)}</span>
                    </span>
                  </button>
                `,
              )
              .join("")}
          </div>
        </article>
      `,
    )
    .join("");
  els.memoirContent.innerHTML = `
    <div class="memoir-stats">
      <span>${memoir.source_count} 段原始回忆</span>
      <span>${memoir.chapters.length} 个章节草稿</span>
      <span>每条都可追溯</span>
    </div>
    ${chapters}
    <p class="memoir-note">${escapeHtml(memoir.note)}</p>
  `;
}

function visibilityLabel(visibility) {
  return {
    private: "只给自己",
    family: "家人可见",
    public: "公开",
  }[visibility] || "未设定";
}

function switchView(viewName) {
  if (!["home", "record", "chat", "memoir", "profile"].includes(viewName)) {
    return;
  }
  state.activeView = viewName;
  document.querySelectorAll(".view").forEach((view) => {
    view.classList.toggle("is-active", view.id === `view-${viewName}`);
  });
  document.querySelectorAll(".tab").forEach((tab) => {
    tab.classList.toggle("is-active", tab.dataset.viewTarget === viewName);
  });
  els.main.scrollTo({ top: 0, behavior: "smooth" });
  if (viewName === "record" && !els.memoryDate.value) {
    els.memoryDate.value = localDateValue();
  }
  if (viewName === "chat") {
    requestAnimationFrame(() => {
      els.main.scrollTo({ top: els.main.scrollHeight, behavior: "smooth" });
    });
  }
  if (viewName === "memoir") {
    loadMemoir();
  }
}

function openDetail(memoryId) {
  const memory = state.memories.find((item) => item.id === memoryId);
  if (!memory) {
    return;
  }
  state.selectedMemoryId = memoryId;
  const tags = [
    ...(memory.tags || []),
    ...(memory.people || []),
    ...(memory.places || []),
  ];
  els.detailContent.innerHTML = `
    <span class="detail-kicker">${escapeHtml(formatShortDate(memory.occurred_at))} · ${escapeHtml(visibilityLabel(memory.visibility))}</span>
    <h2 class="detail-title" id="detail-title">${escapeHtml(memory.title)}</h2>
    <span class="detail-date">${escapeHtml(formatDate(memory.occurred_at))}</span>
    ${
      tags.length
        ? `<div class="detail-tags">${tags.map((tag) => `<span>${escapeHtml(tag)}</span>`).join("")}</div>`
        : ""
    }
    <p class="detail-summary">${escapeHtml(memory.summary)}</p>
    <p class="detail-transcript">${escapeHtml(memory.transcript)}</p>
    <div class="detail-meta-grid">
      <div><span>人物</span><strong>${escapeHtml(memory.people?.join("、") || "未标注")}</strong></div>
      <div><span>地点</span><strong>${escapeHtml(memory.places?.join("、") || "未标注")}</strong></div>
      <div><span>来源</span><strong>${escapeHtml(memory.source || "本机")}</strong></div>
      <div><span>记录时间</span><strong>${escapeHtml(formatDate(memory.created_at))}</strong></div>
    </div>
    <div class="detail-actions">
      <button class="primary-button" type="button" data-discuss-id="${escapeHtml(memory.id)}">
        让小鹿讲讲这段
        <svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-arrow"></use></svg>
      </button>
    </div>
  `;
  els.detailBackdrop.hidden = false;
  requestAnimationFrame(() => els.detailContent.closest(".detail-sheet")?.scrollTo(0, 0));
}

function openProtocol() {
  els.detailContent.innerHTML = `
    <span class="detail-kicker">HARDWARE BRIDGE</span>
    <h2 class="detail-title" id="detail-title">把回忆接到硬件上</h2>
    <p class="detail-subtitle">这一版先把 Web 原型和上下文服务跑通，硬件侧只需要三个动作。</p>
    <div class="protocol-copy">
      <p><code>POST /v1/memories</code><br>录音转写完成后，把文字和人物、地点一起写入。</p>
      <p><code>POST /v1/context</code><br>按键提问时，取回带引用的上下文，适合先做离线演示。</p>
      <p><code>POST /v1/ask</code><br>配置兼容 LLM 后，直接返回可朗读的回答。</p>
      <p>设备重试时带上同一个 <code>client_event_id</code>，不会重复写入。</p>
    </div>
    <div class="detail-actions">
      <button class="secondary-button" id="copy-protocol-endpoint" type="button">复制服务地址</button>
    </div>
  `;
  els.detailBackdrop.hidden = false;
}

function closeDetail() {
  state.selectedMemoryId = null;
  els.detailBackdrop.hidden = true;
}

function appendChat(role, text, sources = []) {
  const message = document.createElement("div");
  message.className = `chat-message ${role}`;
  const avatar = document.createElement("span");
  avatar.className = "chat-avatar";
  avatar.textContent = role === "bot" ? "鹿" : "我";
  const bubble = document.createElement("div");
  bubble.className = "bubble";
  const paragraph = document.createElement("p");
  if (role === "bot") {
    paragraph.innerHTML = formatAnswer(text);
  } else {
    paragraph.textContent = text;
  }
  bubble.appendChild(paragraph);

  if (sources.length) {
    const sourceList = document.createElement("div");
    sourceList.className = "source-list";
    for (const source of sources) {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "source-chip";
      chip.dataset.sourceId = source.memory_id;
      chip.textContent = `${source.citation} · ${source.title}`;
      sourceList.appendChild(chip);
    }
    bubble.appendChild(sourceList);
  }

  const time = document.createElement("span");
  time.className = "bubble-time";
  time.textContent = nowTime();
  bubble.appendChild(time);
  message.append(avatar, bubble);
  els.chatMessages.appendChild(message);
  scrollChatToBottom();
  return message;
}

function appendTyping() {
  const message = document.createElement("div");
  message.className = "chat-message bot";
  message.innerHTML = `
    <span class="chat-avatar">鹿</span>
    <div class="bubble typing-bubble"><i></i><i></i><i></i></div>
  `;
  els.chatMessages.appendChild(message);
  scrollChatToBottom();
  return message;
}

function formatAnswer(text) {
  return escapeHtml(text)
    .replace(/\[M(\d+)\]/g, '<span class="citation">M$1</span>')
    .replace(/\n/g, "<br>");
}

function scrollChatToBottom() {
  requestAnimationFrame(() => {
    els.main.scrollTo({ top: els.main.scrollHeight, behavior: "smooth" });
  });
}

async function sendQuestion(question) {
  const cleaned = String(question || "").trim();
  if (!cleaned || state.chatBusy) {
    return;
  }
  state.chatBusy = true;
  appendChat("user", cleaned);
  els.chatInput.value = "";
  const typing = appendTyping();
  try {
    const response = await api("/v1/ask", {
      method: "POST",
      body: JSON.stringify({
        question: cleaned,
        limit: 6,
        max_chars: 4000,
      }),
    });
    typing.remove();
    appendChat("bot", response.answer, response.sources || []);
  } catch (error) {
    typing.remove();
    if (error.status === 503) {
      try {
        const context = await api("/v1/context", {
          method: "POST",
          body: JSON.stringify({
            question: cleaned,
            limit: 6,
            max_chars: 4000,
          }),
        });
        if (context.sources?.length) {
          appendChat(
            "bot",
            `AI 还没接通，但我先找到了 ${context.sources.length} 段可能有关的回忆。你可以点开下面的引用核对原文。`,
            context.sources,
          );
        } else {
          appendChat("bot", "我在现有回忆里没有找到足够的信息。");
        }
      } catch (contextError) {
        appendChat("bot", `暂时没能取回回忆：${contextError.message}`);
      }
    } else if (error.status === 401) {
      appendChat("bot", "服务要求访问令牌，请到“我的”页面填写后再试。");
    } else {
      appendChat("bot", `暂时无法回答：${error.message}`);
    }
  } finally {
    state.chatBusy = false;
    els.chatInput.focus();
  }
}

async function seedDemo() {
  const button = document.querySelector("#seed-demo");
  if (button) {
    button.disabled = true;
    button.textContent = "正在放入…";
  }
  try {
    for (const memory of demoMemories) {
      await api("/v1/memories", {
        method: "POST",
        body: JSON.stringify(memory),
      });
    }
    await loadMemories();
    switchView("home");
    showToast("示例回忆已经放进时光长河");
  } catch (error) {
    showToast(`示例写入失败：${error.message}`);
  } finally {
    if (button) {
      button.disabled = false;
      button.textContent = "放入示例回忆";
    }
  }
}

function fillSample() {
  const sample = sampleRecords[state.sampleIndex % sampleRecords.length];
  state.sampleIndex += 1;
  els.transcript.value = sample.transcript;
  els.memoryTitle.value = sample.title;
  els.memoryPeople.value = sample.people;
  els.memoryPlaces.value = sample.places;
  els.memoryTags.value = sample.tags;
  showToast("示例已填入，可以继续修改");
}

async function saveMemory() {
  const transcript = els.transcript.value.trim();
  if (!transcript) {
    showToast("先写下一段回忆，再保存");
    els.transcript.focus();
    return;
  }

  const payload = {
    client_event_id: createClientEventId(),
    occurred_at: els.memoryDate.value || localDateValue(),
    transcript,
    people: splitList(els.memoryPeople.value),
    places: splitList(els.memoryPlaces.value),
    tags: splitList(els.memoryTags.value),
    visibility: els.memoryVisibility.value,
    importance: 0.7,
    source: "web",
  };
  if (els.memoryTitle.value.trim()) {
    payload.title = els.memoryTitle.value.trim();
  }

  els.saveMemory.disabled = true;
  els.saveMemory.firstChild.textContent = "正在保存…";
  try {
    await api("/v1/memories", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    await loadMemories();
    resetRecordForm();
    switchView("home");
    showToast("这段时光已经收好了");
  } catch (error) {
    showToast(`保存失败：${error.message}`);
  } finally {
    els.saveMemory.disabled = false;
    els.saveMemory.firstChild.textContent = "保存这段时光";
  }
}

function resetRecordForm() {
  els.transcript.value = "";
  els.memoryTitle.value = "";
  els.memoryPeople.value = "";
  els.memoryPlaces.value = "";
  els.memoryTags.value = "";
  els.memoryDate.value = localDateValue();
  els.memoryVisibility.value = "private";
  els.recordHint.textContent = "按住说话";
  els.recordTimer.textContent = "00:00";
}

function createClientEventId() {
  if (window.crypto?.randomUUID) {
    return `web-${window.crypto.randomUUID()}`;
  }
  return `web-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function startRecording() {
  if (state.isRecording) {
    return;
  }
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Recognition) {
    showToast("当前浏览器不支持语音转写，请直接把这段话写下来");
    els.transcript.focus();
    return;
  }

  state.recordBaseText = els.transcript.value.trim();
  state.recordFinalText = state.recordBaseText;
  state.isRecording = true;
  state.recordStartedAt = Date.now();
  els.voiceStage.classList.add("is-recording");
  els.recordHint.textContent = "正在倾听…";
  els.recordTimer.textContent = "00:00";

  const recognition = new Recognition();
  state.recognition = recognition;
  recognition.lang = "zh-CN";
  recognition.continuous = true;
  recognition.interimResults = true;
  recognition.onresult = (event) => {
    let finalChunk = "";
    let interimChunk = "";
    for (let index = event.resultIndex; index < event.results.length; index += 1) {
      const result = event.results[index];
      if (result.isFinal) {
        finalChunk += result[0].transcript;
      } else {
        interimChunk += result[0].transcript;
      }
    }
    if (finalChunk) {
      state.recordFinalText = [state.recordFinalText, finalChunk]
        .filter(Boolean)
        .join("");
    }
    els.transcript.value = [state.recordFinalText, interimChunk]
      .filter(Boolean)
      .join("");
  };
  recognition.onerror = (event) => {
    if (event.error !== "no-speech" && event.error !== "aborted") {
      showToast("没有听清，再试一次");
    }
    finishRecording();
  };
  recognition.onend = () => {
    if (state.isRecording) {
      finishRecording();
    }
  };

  try {
    recognition.start();
  } catch {
    state.isRecording = false;
    state.recognition = null;
    els.voiceStage.classList.remove("is-recording");
    els.recordHint.textContent = "按住说话";
    showToast("语音识别启动失败，请直接输入");
    return;
  }

  state.recordTimerId = setInterval(() => {
    if (!state.isRecording) {
      return;
    }
    const seconds = Math.floor((Date.now() - state.recordStartedAt) / 1000);
    els.recordTimer.textContent = `${String(Math.floor(seconds / 60)).padStart(2, "0")}:${String(seconds % 60).padStart(2, "0")}`;
    if (seconds >= 120) {
      finishRecording();
    }
  }, 250);
}

function finishRecording() {
  if (!state.isRecording) {
    return;
  }
  state.isRecording = false;
  if (state.recordTimerId) {
    clearInterval(state.recordTimerId);
    state.recordTimerId = null;
  }
  els.voiceStage.classList.remove("is-recording");
  els.recordHint.textContent = "已停止，可以编辑文字";
  const recognition = state.recognition;
  state.recognition = null;
  if (recognition) {
    recognition.onend = null;
    recognition.onerror = null;
    try {
      recognition.stop();
    } catch {
      // The browser may have already stopped the recognizer.
    }
  }
}

async function copyText(value) {
  if (navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(value);
      return true;
    } catch {
      // Fall through to the older clipboard path.
    }
  }
  const textarea = document.createElement("textarea");
  textarea.value = value;
  textarea.style.position = "fixed";
  textarea.style.opacity = "0";
  document.body.appendChild(textarea);
  textarea.select();
  const copied = document.execCommand("copy");
  textarea.remove();
  return copied;
}

async function exportMemories() {
  try {
    const payload = await api(`/v1/memories?limit=${API_LIMIT}`);
    const blob = new Blob(
      [
        JSON.stringify(
          {
            exported_at: new Date().toISOString(),
            memories: payload.memories || [],
          },
          null,
          2,
        ),
      ],
      { type: "application/json;charset=utf-8" },
    );
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `memoir-export-${localDateValue()}.json`;
    link.click();
    URL.revokeObjectURL(url);
    showToast("回忆 JSON 已开始下载");
  } catch (error) {
    showToast(`导出失败：${error.message}`);
  }
}

function bindEvents() {
  document.addEventListener("click", (event) => {
    const target = event.target instanceof Element ? event.target : null;
    if (!target) {
      return;
    }

    const seedButton = target.closest("#seed-demo");
    if (seedButton) {
      seedDemo();
      return;
    }

    if (target.closest("#copy-protocol-endpoint")) {
      copyText(window.location.origin).then((copied) => {
        showToast(copied ? "服务地址已复制" : window.location.origin);
      });
      return;
    }

    const viewTarget = target.closest("[data-view-target]");
    if (viewTarget) {
      event.preventDefault();
      switchView(viewTarget.dataset.viewTarget);
      return;
    }

    const sourceChip = target.closest("[data-source-id]");
    if (sourceChip) {
      openDetail(sourceChip.dataset.sourceId);
      return;
    }

    const memoryTarget = target.closest("[data-memory-id]");
    if (memoryTarget) {
      openDetail(memoryTarget.dataset.memoryId);
      return;
    }

    const discussButton = target.closest("[data-discuss-id]");
    if (discussButton) {
      const memory = state.memories.find(
        (item) => item.id === discussButton.dataset.discussId,
      );
      closeDetail();
      switchView("chat");
      if (memory) {
        els.chatInput.value = `请根据《${memory.title}》这段回忆，说说当时可能是什么感受？只使用原文中的事实。`;
        els.chatInput.focus();
      }
      return;
    }
  });

  document.querySelector("#quick-record").addEventListener("click", () => {
    switchView("record");
  });
  document.querySelector("#fill-sample").addEventListener("click", fillSample);
  els.saveMemory.addEventListener("click", saveMemory);

  els.recordButton.addEventListener("pointerdown", (event) => {
    event.preventDefault();
    try {
      els.recordButton.setPointerCapture(event.pointerId);
    } catch {
      // Pointer capture is a progressive enhancement.
    }
    startRecording();
  });
  els.recordButton.addEventListener("pointerup", finishRecording);
  els.recordButton.addEventListener("pointercancel", finishRecording);
  els.recordButton.addEventListener("keydown", (event) => {
    if (event.key === " " || event.key === "Enter") {
      event.preventDefault();
      startRecording();
    }
  });
  els.recordButton.addEventListener("keyup", (event) => {
    if (event.key === " " || event.key === "Enter") {
      finishRecording();
    }
  });

  els.chatForm.addEventListener("submit", (event) => {
    event.preventDefault();
    sendQuestion(els.chatInput.value);
  });
  document.querySelectorAll("[data-question]").forEach((button) => {
    button.addEventListener("click", () => {
      sendQuestion(button.dataset.question);
    });
  });

  document.querySelector("#copy-endpoint").addEventListener("click", async () => {
    const copied = await copyText(window.location.origin);
    showToast(copied ? "API 地址已复制" : window.location.origin);
  });
  document.querySelector("#show-protocol").addEventListener("click", openProtocol);
  document.querySelector("#export-data").addEventListener("click", exportMemories);
  els.refreshMemoir.addEventListener("click", loadMemoir);
  document.querySelector("#save-token").addEventListener("click", loadSavedToken);

  els.closeDetail.addEventListener("click", closeDetail);
  els.detailBackdrop.addEventListener("click", (event) => {
    if (event.target === els.detailBackdrop) {
      closeDetail();
    }
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !els.detailBackdrop.hidden) {
      closeDetail();
    }
  });
  els.heroCard.addEventListener("keydown", (event) => {
    if ((event.key === "Enter" || event.key === " ") && state.memories[0]) {
      event.preventDefault();
      openDetail(state.memories[0].id);
    }
  });
}

function loadSavedToken() {
  const token = els.tokenInput.value.trim();
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
    showToast("访问令牌已保存到本机");
  } else {
    localStorage.removeItem(TOKEN_KEY);
    showToast("已清除访问令牌");
  }
  loadMemories();
}

async function init() {
  const now = new Date();
  const weekdays = ["周日", "周一", "周二", "周三", "周四", "周五", "周六"];
  els.todayLabel.textContent = `${now.getFullYear()}.${String(now.getMonth() + 1).padStart(2, "0")}.${String(now.getDate()).padStart(2, "0")} · ${weekdays[now.getDay()]}`;
  els.memoryDate.value = localDateValue();
  els.tokenInput.value = localStorage.getItem(TOKEN_KEY) || "";

  const art = els.heroCard.querySelector(".hero-art");
  heroArtMarkup = art ? art.outerHTML : "";
  heroPlaceholderMarkup = els.heroCard.innerHTML;

  bindEvents();
  await loadMemories();
}

init();

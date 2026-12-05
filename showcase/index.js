const layers = {
  l0: {
    index: "L0",
    kicker: "LOSSLESS EVENT LOG",
    title: "每一次听见，都先原样留下。",
    copy: "用户、助手、工具、情绪和设备事件进入不可变日志。摘要是后来生成的，原文永远可以回去。",
  },
  l1: {
    index: "L1",
    kicker: "SUMMARY DAG",
    title: "旧对话被压缩，但没有被丢掉。",
    copy: "每条摘要都保留来源事件指针。需要细节时，可以沿着摘要回到那句原话，而不是只相信模型的二手总结。",
  },
  l2: {
    index: "L2",
    kicker: "FACTS / ENTITIES",
    title: "偏好不是一个标签，是一条有出处的证据。",
    copy: "人物、关系、饮食、穿衣、居住、出行和语言习惯进入结构化事实库。旧事实可以被纠正，而不是越叠越错。",
  },
  l3: {
    index: "L3",
    kicker: "EPISODES",
    title: "故事需要的是场景，不是关键词。",
    copy: "时间、人物、地点、气味、声音和情绪组成可检索的回忆片段。检索找到的不是一句摘要，而是一段可以回到现场的时光。",
  },
  l4: {
    index: "L4",
    kicker: "ALWAYS-LOADED PROFILE",
    title: "先认识这个人，再回答这个问题。",
    copy: "SOUL、USER、STYLE、INTERVIEW 四份小画像在上下文里保持轻量：小鹿是谁、用户是谁、怎么说话、下一次该问什么。",
  },
};

const tabs = document.querySelectorAll(".layer-tab");
const layerIndex = document.querySelector("#layer-index");
const layerKicker = document.querySelector("#layer-kicker");
const layerTitle = document.querySelector("#layer-title");
const layerCopy = document.querySelector("#layer-copy");

tabs.forEach((tab) => {
  tab.addEventListener("click", () => {
    const layer = layers[tab.dataset.layer];
    tabs.forEach((item) => item.classList.toggle("is-active", item === tab));
    layerIndex.textContent = layer.index;
    layerKicker.textContent = layer.kicker;
    layerTitle.textContent = layer.title;
    layerCopy.textContent = layer.copy;
  });
});

const revealObserver = new IntersectionObserver(
  (entries) => {
    for (const entry of entries) {
      if (entry.isIntersecting) {
        entry.target.classList.add("is-visible");
        revealObserver.unobserve(entry.target);
      }
    }
  },
  { threshold: 0.08, rootMargin: "0px 0px -5% 0px" },
);

document.querySelectorAll("[data-reveal]").forEach((element) => {
  revealObserver.observe(element);
});

const progress = document.querySelector("#scroll-progress");
function updateProgress() {
  const scrollable = document.documentElement.scrollHeight - window.innerHeight;
  const value = scrollable > 0 ? (window.scrollY / scrollable) * 100 : 0;
  progress.style.width = `${value}%`;
}

window.addEventListener("scroll", updateProgress, { passive: true });
updateProgress();

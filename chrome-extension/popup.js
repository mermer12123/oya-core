const titleEl = document.getElementById("videoTitle");
const metaEl = document.getElementById("videoMeta");
const button = document.getElementById("startButton");
const dot = document.getElementById("statusDot");
const note = document.getElementById("note");

let active = false;
let currentTabId = null;

function formatTime(seconds) {
  if (!seconds) return "Süre bilgisi yok";
  const m = Math.floor(seconds / 60);
  const s = Math.floor(seconds % 60);
  return `${m}:${String(s).padStart(2, "0")}`;
}

async function init() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  currentTabId = tab?.id ?? null;
  if (!currentTabId) {
    titleEl.textContent = "Sekme bulunamadı";
    metaEl.textContent = "Bir video sekmesi aç.";
    return;
  }
  try {
    const response = await chrome.tabs.sendMessage(currentTabId, { type: "OYA_DUB_GET_VIDEO" });
    const video = response?.video;
    if (!video) {
      titleEl.textContent = "Desteklenen video bulunamadı";
      metaEl.textContent = "Bu sayfada algılanabilir bir HTML5 video yok.";
      button.textContent = "Video bekleniyor";
      button.disabled = true;
      return;
    }
    titleEl.textContent = video.title;
    metaEl.textContent = `${video.source} · ${formatTime(video.currentTime)} / ${formatTime(video.duration)}`;
    button.disabled = false;
    button.textContent = "Dublaj motoru henüz bağlı değil";
    button.disabled = true;
    dot.classList.add("on");
    note.textContent = "Video algılandı. Bu yapı şu anda yalnızca video bilgisini algılar; ses yakalama ve Türkçe dublaj masaüstü motoru eklendiğinde etkinleşecek.";
  } catch {
    titleEl.textContent = "Bu sayfa okunamıyor";
    metaEl.textContent = "Chrome'un dahili sayfalarında video algılama desteklenmez.";
    button.disabled = true;
  }
}

init();
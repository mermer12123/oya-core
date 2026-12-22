(() => {
  if (window.__oyaDubContentLoaded) return;
  window.__oyaDubContentLoaded = true;

  function getVideoInfo() {
    const videos = [...document.querySelectorAll("video")];
    const video = videos.find(v => v.readyState > 0 && v.getBoundingClientRect().width > 0) || videos[0];
    if (!video) return null;
    return {
      title: document.title || "Adsız video",
      currentTime: Number.isFinite(video.currentTime) ? video.currentTime : 0,
      duration: Number.isFinite(video.duration) ? video.duration : 0,
      paused: video.paused,
      source: location.origin
    };
  }

  chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
    if (message?.type === "OYA_DUB_GET_VIDEO") {
      sendResponse({ ok: true, video: getVideoInfo() });
    }
    return true;
  });
})();
async function loadHome() {
  await fetchDataset();
}

bindRefresh(loadHome);
loadHome().catch((err) => {
  document.getElementById("metaCard").textContent = `载入失败：${err.message}`;
});

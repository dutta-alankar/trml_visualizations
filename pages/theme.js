// Theme button: dark <-> light, remembered; pauses the movie of the theme that is hidden.
(function () {
  var root = document.documentElement;
  var dark = window.matchMedia("(prefers-color-scheme: dark)");
  function current() {
    return root.getAttribute("data-theme") || (dark.matches ? "dark" : "light");
  }
  function sync() {
    var hidden = current() === "dark" ? "light" : "dark";
    document.querySelectorAll("video.only-" + hidden).forEach(function (v) { v.pause(); });
    document.getElementById("theme").textContent = current() === "dark" ? "Light theme" : "Dark theme";
  }
  document.getElementById("theme").addEventListener("click", function () {
    var next = current() === "dark" ? "light" : "dark";
    root.setAttribute("data-theme", next);
    localStorage.setItem("theme", next);
    sync();
  });
  dark.addEventListener("change", sync);
  sync();
})();

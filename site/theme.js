(function () {
  var root = document.documentElement;
  var theme = "dark";
  try {
    if (window.localStorage.getItem("cv-theme") === "light") theme = "light";
  } catch (ignore) {}
  root.dataset.theme = theme;

  // Keep the control hidden until it is ready to work.
  document.addEventListener("DOMContentLoaded", function () {
    var button = document.querySelector(".theme-toggle");
    if (!button) return;
    function update() {
      var light = root.dataset.theme === "light";
      button.setAttribute("aria-pressed", light ? "true" : "false");
      button.setAttribute("aria-label", light ? button.getAttribute("data-dark-aria") : button.getAttribute("data-light-aria"));
      button.textContent = light ? button.getAttribute("data-dark-label") : button.getAttribute("data-light-label");
    }
    button.addEventListener("click", function () {
      root.dataset.theme = root.dataset.theme === "light" ? "dark" : "light";
      update();
      try { window.localStorage.setItem("cv-theme", root.dataset.theme); } catch (ignore) {}
    });
    button.style.display = "inline-flex";
    update();
  });

  // Let details provide no-JavaScript access, with small dismissal helpers.
  document.addEventListener("keydown", function (event) {
    var menu = document.querySelector(".menu-wrap[open]");
    if (event.key === "Escape" && menu) {
      menu.open = false;
      menu.querySelector("summary").focus();
    }
  });
  document.addEventListener("click", function (event) {
    var menu = document.querySelector(".menu-wrap[open]");
    if (menu && !menu.contains(event.target)) menu.open = false;
    if (menu && event.target.closest && event.target.closest(".menu-wrap nav a")) menu.open = false;
  });

  try {
    document.addEventListener("DOMContentLoaded", function () {
      var mobileFolds = Array.prototype.slice.call(document.querySelectorAll("details.mobile-fold"));
      var closedFolds = Array.prototype.slice.call(document.querySelectorAll("details.fold-closed"));
      var media = window.matchMedia("(max-width: 719px)");
      var printFolds = [];
      var printStates = [];
      function syncMobileFolds() { mobileFolds.forEach(function (fold) { fold.open = !media.matches; }); }
      function closeSecondaryFolds() { closedFolds.forEach(function (fold) { fold.open = false; }); }
      syncMobileFolds();
      closeSecondaryFolds();
      if (media.addEventListener) media.addEventListener("change", syncMobileFolds);
      else if (media.addListener) media.addListener(syncMobileFolds);
      window.addEventListener("beforeprint", function () {
        printFolds = Array.prototype.slice.call(document.querySelectorAll("details:not(.menu-wrap)"));
        printStates = printFolds.map(function (fold) { return fold.open; });
        printFolds.forEach(function (fold) { fold.open = true; });
      });
      window.addEventListener("afterprint", function () {
        printFolds.forEach(function (fold, index) { fold.open = printStates[index]; });
        syncMobileFolds();
        closeSecondaryFolds();
        printFolds = [];
        printStates = [];
      });
    });
  } catch (ignore) {}
}());

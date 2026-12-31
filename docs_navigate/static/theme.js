// Sets the chosen theme before the page is drawn, so that it doesn't flash in the other one.
// The switch itself is in app.js.
(function () {
  "use strict";
  try {
    var theme = localStorage.getItem("docs-navigate:theme");
    if (theme === "light" || theme === "dark") document.documentElement.setAttribute("data-theme", theme);
  } catch (error) {
    // Storage can be turned off. The theme of the system is used then.
  }
})();

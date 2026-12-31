// Opens pages without loading the sidebar again, and remembers how the sidebar was left:
// which folders are folded and how far it is scrolled. It also has the switch between
// the light and the dark theme, and the buttons that go to the top. Without this script
// the app still works, with a full page load for every link.
(function () {
  "use strict";

  var FOLDERS = "docs-navigate:folders"; // localStorage: {address of a folder: open or not}
  var SCROLL = "docs-navigate:scroll"; // sessionStorage: how far the sidebar is scrolled
  var THEME = "docs-navigate:theme"; // localStorage: light or dark, once the switch was used
  var LONG_PAGE = 1.5; // a page this many screens high gets a button to the top at its end
  var FAR_DOWN = 200; // the sidebar scrolled this many pixels gets its button to the top
  var sidebar = document.querySelector(".sidebar");
  var tree = document.getElementById("tree");
  var shown = location.pathname + location.search;
  var latest = 0;
  if (!sidebar || !tree) return;
  var canLoad = window.fetch && window.DOMParser && history.pushState;
  var themeButton = document.getElementById("theme");
  var navTop = document.getElementById("nav-top");

  function read(storage, key, fallback) {
    try {
      var value = JSON.parse(storage.getItem(key));
      return value === null ? fallback : value;
    } catch (error) {
      return fallback;
    }
  }

  function write(storage, key, value) {
    try {
      storage.setItem(key, JSON.stringify(value));
    } catch (error) {
      // Storage can be turned off. The sidebar then forgets its state on a reload.
    }
  }

  function folderOf(details) {
    var link = details.querySelector("summary a");
    return link && link.getAttribute("href");
  }

  // Fold and unfold the folders the way they were left.
  function restoreFolders() {
    var saved = read(localStorage, FOLDERS, {});
    tree.querySelectorAll("details").forEach(function (details) {
      var folder = folderOf(details);
      if (Object.prototype.hasOwnProperty.call(saved, folder)) details.open = saved[folder];
    });
  }

  // Mark the page at address in the sidebar. With reveal, scroll the sidebar if the page can't be seen.
  function showCurrent(address, reveal) {
    tree.querySelectorAll("li.current").forEach(function (item) {
      item.classList.remove("current");
    });
    var links = tree.querySelectorAll("li > a");
    for (var index = 0; index < links.length; index++) {
      if (links[index].getAttribute("href") !== address) continue;
      var item = links[index].parentNode;
      item.classList.add("current");
      for (var parent = item.parentNode; parent && parent !== tree; parent = parent.parentNode) {
        if (parent.tagName === "DETAILS") parent.open = true;
      }
      if (reveal) links[index].scrollIntoView({ block: "nearest" });
      return;
    }
  }

  // The folders and pages of a sidebar, without what is selected, folded or unfolded.
  function shape(element) {
    return element.innerHTML.replace(/ class="(current)?"/g, "").replace(/<details open="">/g, "<details>");
  }

  // Bring the sidebar up to date with the one of a newly loaded page. It is only
  // replaced if files were added, removed or changed on disk.
  function updateTree(newTree) {
    if (shape(newTree) !== shape(tree)) {
      var top = sidebar.scrollTop;
      tree.innerHTML = newTree.innerHTML;
      restoreFolders();
      sidebar.scrollTop = top;
    }
    var current = newTree.querySelector("li.current > a");
    showCurrent(current && current.getAttribute("href"), true);
  }

  // Show the page at address. push adds it to the history of the browser, and
  // top is how far down to scroll, for going back.
  function load(address, push, top) {
    var url = new URL(address, location.href);
    var request = ++latest;
    fetch(url.href)
      .then(function (response) {
        if ((response.headers.get("Content-Type") || "").indexOf("text/html") !== 0) throw new Error("not a page");
        return response.text().then(function (text) {
          if (request !== latest) return; // another link was clicked meanwhile
          var page = new DOMParser().parseFromString(text, "text/html");
          var main = page.querySelector("main");
          var newTree = page.getElementById("tree");
          if (!main || !newTree) throw new Error("not a page of the app");
          if (push) {
            history.replaceState({ top: window.scrollY }, "");
            history.pushState({}, "", response.url.split("#")[0] + url.hash);
          }
          shown = location.pathname + location.search;
          document.title = page.title;
          document.querySelector("main").innerHTML = main.innerHTML;
          var search = sidebar.querySelector("input[name=q]");
          var newSearch = page.querySelector(".sidebar input[name=q]");
          if (search && newSearch && document.activeElement !== search) search.value = newSearch.value;
          updateTree(newTree);
          var target = url.hash && document.getElementById(decodeURIComponent(url.hash.slice(1)));
          if (typeof top === "number") window.scrollTo(0, top);
          else if (target) target.scrollIntoView();
          else window.scrollTo(0, 0);
          offerTop();
        });
      })
      .catch(function () {
        // A picture, another kind of file, or the app was stopped: let the browser open it.
        if (request !== latest) return;
        if (push) location.assign(url.href);
        else location.reload();
      });
  }

  // Show the button to the top at the end of the page only if the page is long.
  function offerTop() {
    var button = document.querySelector(".to-top");
    if (button) button.hidden = document.documentElement.scrollHeight <= LONG_PAGE * window.innerHeight;
  }

  document.addEventListener("click", function (event) {
    if (event.target.closest && event.target.closest(".to-top button")) {
      window.scrollTo({ top: 0, behavior: "smooth" });
      return;
    }
    if (!canLoad || event.defaultPrevented || event.button !== 0) return;
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    var link = event.target.closest ? event.target.closest("a[href]") : null;
    if (!link || link.target || link.hasAttribute("download") || link.origin !== location.origin) return;
    if (link.pathname.indexOf("/_static/") === 0) return;
    if (link.pathname + link.search === shown && link.hash) return; // a heading on this page
    event.preventDefault();
    load(link.href, true);
  });

  sidebar.querySelector("form").addEventListener("submit", function (event) {
    if (!canLoad) return;
    event.preventDefault();
    load("/search?q=" + encodeURIComponent(this.elements.q.value), true);
  });

  window.addEventListener("popstate", function (event) {
    if (!canLoad) return;
    if (location.pathname + location.search === shown) return; // only the heading changed
    load(location.href, false, (event.state && event.state.top) || 0);
  });

  // A toggle doesn't bubble, so listen while it travels down to the folder.
  tree.addEventListener(
    "toggle",
    function (event) {
      var folder = event.target.tagName === "DETAILS" && folderOf(event.target);
      if (!folder) return;
      var saved = read(localStorage, FOLDERS, {});
      saved[folder] = event.target.open;
      write(localStorage, FOLDERS, saved);
    },
    true
  );

  sidebar.addEventListener(
    "scroll",
    function () {
      write(sessionStorage, SCROLL, sidebar.scrollTop);
      if (navTop) navTop.hidden = sidebar.scrollTop < FAR_DOWN;
    },
    { passive: true }
  );

  if (navTop) {
    navTop.addEventListener("click", function () {
      sidebar.scrollTo({ top: 0, behavior: "smooth" });
    });
  }

  // The switch turns on the theme that is not shown now, and keeps it for the next visits.
  if (themeButton) {
    themeButton.hidden = false;
    themeButton.addEventListener("click", function () {
      var root = document.documentElement;
      var dark = root.getAttribute("data-theme")
        ? root.getAttribute("data-theme") === "dark"
        : window.matchMedia("(prefers-color-scheme: dark)").matches;
      root.setAttribute("data-theme", dark ? "light" : "dark");
      try {
        localStorage.setItem(THEME, dark ? "light" : "dark");
      } catch (error) {
        // Storage can be turned off. The theme then lasts until the page is loaded again.
      }
    });
  }

  window.addEventListener("resize", offerTop);

  // After a reload the sidebar goes back to where it was. When the app is first
  // opened, it scrolls to the page that is shown.
  restoreFolders();
  var top = read(sessionStorage, SCROLL, null);
  if (top !== null) sidebar.scrollTop = top;
  var current = tree.querySelector("li.current > a");
  if (current) showCurrent(current.getAttribute("href"), top === null);
  if (navTop) navTop.hidden = sidebar.scrollTop < FAR_DOWN;
  offerTop();
})();

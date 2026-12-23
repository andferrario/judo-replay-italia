// Visit statistics with Umami (no cookies), shared by the home and the tournament pages.
// The Umami script (in <head>, deferred) runs after this one, and an ad blocker may stop it:
// events wait until it is there and are dropped if it never comes. It sends only from the
// public site (data-domains), so local copies of the site count nothing.
// Each event has a name (in English, listed in docs/analytics.md) and at most one detail: Umami bills every detail as one more event.
const statQueue = [];
function stat(name, detail) {
  const send = () => (name ? window.umami.track(name, detail === undefined ? undefined : { detail })
                           : window.umami.track());
  if (window.umami) send(); else statQueue.push(send);
}
addEventListener("DOMContentLoaded", () => { if (window.umami) statQueue.splice(0).forEach((send) => send()); });

stat();  // the visit itself (Umami's own page tracking is off: it would count every search keystroke)

document.addEventListener("click", (e) => {
  const a = e.target.closest("a");
  if (!a) return;
  if (a.href.startsWith("https://tally.so/")) stat("feedback");
  else if (a.closest("main") && a.querySelector(".txt b")) stat("open_tournament", a.querySelector(".txt b").textContent);
});

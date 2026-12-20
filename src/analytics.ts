// Counts page views with Vercel Web Analytics, which sets no cookies. Local servers are not counted.
// To leave a browser out of the count, open the site once with ?notrack in it; ?track puts it back.
const isLocal = /^(localhost|127\.0\.0\.1|\[::1\])$/.test(location.hostname);

function optedOut(): boolean {
  try {
    const query = new URLSearchParams(location.search);
    if (query.has("notrack")) localStorage.setItem("notrack", "1");
    if (query.has("track")) localStorage.removeItem("notrack");
    return localStorage.getItem("notrack") !== null;
  } catch {
    // Storage is unavailable, so the visit is counted.
    return false;
  }
}

if (!isLocal && !optedOut()) {
  const script = document.createElement("script");
  script.defer = true;
  script.src = "/_vercel/insights/script.js";
  document.head.append(script);
}

export {};

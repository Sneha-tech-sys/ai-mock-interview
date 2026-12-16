// Apply the saved theme before first paint (dark unless the user chose light).
// A separate file (not inline) so the Content-Security-Policy can forbid inline scripts.
try {
  if (localStorage.getItem("theme") === "light") document.documentElement.classList.remove("dark");
} catch {
  /* storage blocked: keep dark */
}

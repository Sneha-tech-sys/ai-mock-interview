import { createContext, useCallback, useContext, useEffect, useState } from "react";

const STORAGE_KEY = "theme";
const ThemeContext = createContext({ theme: "dark", toggle: () => {} });

// Chart colours per theme (SVG attributes can't follow the CSS variables on their own).
// Series steps from the validated reference palette: slot 1 light / dark.
export const CHART_COLORS = {
  light: { series: "#257de0", text: "#334155", textSecondary: "#64748b", grid: "#e2e8f0", surface: "#ffffff", cursor: "#f1f5f9" },
  dark: { series: "#338ced", text: "#c8d0dd", textSecondary: "#8d98ad", grid: "#232a3b", surface: "#10141f", cursor: "#1a2030" },
};

function currentTheme() {
  return document.documentElement.classList.contains("dark") ? "dark" : "light";
}

export function ThemeProvider({ children }) {
  const [theme, setTheme] = useState(currentTheme);

  useEffect(() => {
    const root = document.documentElement;
    root.classList.add("theme-transition");
    root.classList.toggle("dark", theme === "dark");
    root.querySelector('meta[name="theme-color"]')?.setAttribute("content", theme === "dark" ? "#07090f" : "#f6f7fb");
    const t = setTimeout(() => root.classList.remove("theme-transition"), 250);
    return () => clearTimeout(t);
  }, [theme]);

  const toggle = useCallback(() => {
    setTheme((t) => {
      const next = t === "dark" ? "light" : "dark";
      localStorage.setItem(STORAGE_KEY, next);
      return next;
    });
  }, []);

  return <ThemeContext.Provider value={{ theme, toggle }}>{children}</ThemeContext.Provider>;
}

export function useTheme() {
  return useContext(ThemeContext);
}

export function useChartColors() {
  return CHART_COLORS[useTheme().theme];
}

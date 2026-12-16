import { useEffect, useState } from "react";

export type ThemeMode = "dark" | "light";

export function useTheme(initialTheme: ThemeMode = "dark") {
  const [theme, setTheme] = useState<ThemeMode>(() => {
    const saved = localStorage.getItem("ipo_intel_theme");
    return saved === "light" || saved === "dark" ? saved : initialTheme;
  });

  useEffect(() => {
    const root = document.documentElement;
    if (theme === "dark") {
      root.classList.add("dark");
    } else {
      root.classList.remove("dark");
    }
    localStorage.setItem("ipo_intel_theme", theme);
  }, [theme]);

  const toggleTheme = () => setTheme((prev) => (prev === "dark" ? "light" : "dark"));

  return { theme, setTheme, toggleTheme };
}

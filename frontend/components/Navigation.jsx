import { useEffect, useState } from "react";
import {
  LayoutDashboard,
  Layers,
  HeartPulse,
  Newspaper,
  BookOpen,
  ChartColumn,
  Columns2,
  FileText,
  Table2,
  Moon,
  ChartLine,
  Sun,
} from "lucide-react";
const pages = [
  ["dashboard", "Dashboard", Layers],
  ["health", "Financial health", HeartPulse],
  ["news", "Financial news", Newspaper],
  ["research", "Company research", BookOpen],
  ["overview", "Overview", LayoutDashboard],
  ["prices", "Prices", ChartLine],
  ["trends", "Trends", ChartColumn],
  ["compare", "Compare", Columns2],
  ["details", "Company details", FileText],
  ["companies", "Companies", Table2],
];
function current() {
  return pages.find(([id]) => location.hash === "#" + id)?.[0] ?? "dashboard";
}
export function usePage() {
  const [page, set] = useState(current);
  useEffect(() => {
    function change() {
      set(current());
      window.scrollTo(0, 0);
    }
    window.addEventListener("hashchange", change);
    return () => window.removeEventListener("hashchange", change);
  }, []);
  return page;
}
export function Navigation({ page }) {
  return (
    <nav aria-label="Financial dashboard">
      {pages.map(([id, label, Icon]) => (
        <a
          key={id}
          href={"#" + id}
          aria-current={id === page ? "page" : undefined}
        >
          <Icon size={17} />
          {label}
        </a>
      ))}
    </nav>
  );
}
export function Theme() {
  const [dark, set] = useState(
    () => (localStorage.getItem("ml-theme") ?? (window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "dark" : "light")) === "dark",
  );
  useEffect(() => {
    document.documentElement.classList.toggle("night", dark);
    localStorage.setItem("ml-theme", dark ? "dark" : "light");
  }, [dark]);
  return (
    <button
      className="refresh"
      aria-label={dark ? "Light mode" : "Dark mode"}
      onClick={() => set(!dark)}
    >
      {dark ? <Sun size={18} /> : <Moon size={18} />}
    </button>
  );
}

import { BrowserRouter } from "react-router-dom";
import ErrorBoundary from "./components/custom/Error/errorBoundary.jsx";
import { createRoot } from "react-dom/client";
import "./assets/styles/css/MainStyle.css";
import "./assets/styles/css/Nomalize.css";
import "bootstrap/dist/css/bootstrap.min.css";
import App from "./App.jsx";

const rootElement = document.getElementById("root");
if (!rootElement) {
  throw new Error("No se encontró el elemento con id='root'");
}

window.addEventListener("error", (e) => {
  console.error("Error global:", e.message, e.error);
});

window.addEventListener("unhandledrejection", (e) => {
  console.error("Promesa no econtrada:", e.reason);
});

createRoot(rootElement).render(
  <BrowserRouter>
    <ErrorBoundary>
      <App />
    </ErrorBoundary>
  </BrowserRouter>
);

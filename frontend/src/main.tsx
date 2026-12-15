import "./styles/index.css";
import "./styles/ide.css";
import "./styles/mac.css";
import React from "react";
import ReactDOM from "react-dom/client";
import { App } from "./app/App";
import { Providers } from "./app/providers";

if (location.protocol === "vsk:") {
  document.documentElement.dataset.desktop = navigator.platform.startsWith("Win") ? "windows" : "mac";
}

ReactDOM.createRoot(document.getElementById("root") as HTMLElement).render(
  <React.StrictMode>
    <Providers>
      <App />
    </Providers>
  </React.StrictMode>,
);

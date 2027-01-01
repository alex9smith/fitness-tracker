import React from "react";
import ReactDOM from "react-dom/client";
import { createBrowserRouter } from "react-router";
import { RouterProvider } from "react-router/dom";
import "@fontsource-variable/figtree";
import "./index.css";

import Home from "./components/Home/Home";
import Layout from "./components/Layout/Layout";
import layoutLoader from "./components/Layout/loader";
import LoadError from "./components/LoadError/LoadError";
import NotFound from "./components/NotFound/NotFound";
import Settings from "./components/Settings/Settings";
import TopNav from "./components/TopNav/TopNav";

const router = createBrowserRouter([
  {
    HydrateFallback: TopNav,
    ErrorBoundary: LoadError,
    children: [
      {
        id: "layout",
        element: <Layout />,
        loader: layoutLoader,
        children: [
          { path: "/", element: <Home /> },
          { path: "settings", element: <Settings /> },
        ],
      },
      { path: "*", element: <NotFound /> },
    ],
  },
]);

const root = ReactDOM.createRoot(document.getElementById("root"));
root.render(
  <React.StrictMode>
    <RouterProvider router={router} />
  </React.StrictMode>
);

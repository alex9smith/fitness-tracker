import React from "react";
import ReactDOM from "react-dom/client";
import { createBrowserRouter } from "react-router";
import { RouterProvider } from "react-router/dom";
import "@fontsource-variable/figtree";
import "./index.css";

import AddActivity from "./components/AddActivity/AddActivity";
import addActivityLoader from "./components/AddActivity/loader";
import Equipment from "./components/Equipment/Equipment";
import equipmentLoader from "./components/Equipment/loader";
import Goals from "./components/Goals/Goals";
import goalsLoader from "./components/Goals/loader";
import Heatmap from "./components/Heatmap/Heatmap";
import heatmapLoader from "./components/Heatmap/loader";
import Home from "./components/Home/Home";
import homeLoader from "./components/Home/loader";
import Layout from "./components/Layout/Layout";
import layoutLoader from "./components/Layout/loader";
import LoadError from "./components/LoadError/LoadError";
import NotFound from "./components/NotFound/NotFound";
import Activity from "./components/Activity/Activity";
import activityLoader from "./components/Activity/loader";
import Activities from "./components/Activities/Activities";
import activitiesLoader from "./components/Activities/loader";
import RoutePlanner from "./components/RoutePlanner/RoutePlanner";
import routePlannerLoader from "./components/RoutePlanner/loader";
import Routes from "./components/Routes/Routes";
import routesLoader from "./components/Routes/loader";
import Settings from "./components/Settings/Settings";
import settingsLoader from "./components/Settings/loader";
import Stats from "./components/Stats/Stats";
import statsLoader from "./components/Stats/loader";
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
          { path: "/", element: <Home />, loader: homeLoader },
          { path: "activities", element: <Activities />, loader: activitiesLoader },
          { path: "activities/:activityId", element: <Activity />, loader: activityLoader },
          { path: "equipment", element: <Equipment />, loader: equipmentLoader },
          { path: "heatmap", element: <Heatmap />, loader: heatmapLoader },
          { path: "routes", element: <Routes />, loader: routesLoader },
          { path: "routes/new", element: <RoutePlanner />, loader: routePlannerLoader },
          { path: "routes/:routeId", element: <RoutePlanner />, loader: routePlannerLoader },
          { path: "goals", element: <Goals />, loader: goalsLoader },
          { path: "stats", element: <Stats />, loader: statsLoader },
          { path: "add", element: <AddActivity />, loader: addActivityLoader },
          { path: "settings", element: <Settings />, loader: settingsLoader },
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

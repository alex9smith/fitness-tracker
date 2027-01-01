import React from "react";
import ReactDOM from "react-dom/client";
import { createBrowserRouter } from "react-router";
import { RouterProvider } from "react-router/dom";
import "@fontsource-variable/figtree";
import "./index.css";

import AddRide from "./components/AddRide/AddRide";
import Bikes from "./components/Bikes/Bikes";
import bikesLoader from "./components/Bikes/loader";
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
import Ride from "./components/Ride/Ride";
import rideLoader from "./components/Ride/loader";
import Rides from "./components/Rides/Rides";
import ridesLoader from "./components/Rides/loader";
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
          { path: "rides", element: <Rides />, loader: ridesLoader },
          { path: "rides/:rideId", element: <Ride />, loader: rideLoader },
          { path: "bikes", element: <Bikes />, loader: bikesLoader },
          { path: "heatmap", element: <Heatmap />, loader: heatmapLoader },
          { path: "goals", element: <Goals />, loader: goalsLoader },
          { path: "stats", element: <Stats />, loader: statsLoader },
          { path: "add", element: <AddRide /> },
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

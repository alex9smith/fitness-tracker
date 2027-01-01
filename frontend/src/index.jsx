import React from "react";
import ReactDOM from "react-dom/client";
import { createBrowserRouter } from "react-router";
import { RouterProvider } from "react-router/dom";
import "@fontsource-variable/figtree";
import "./index.css";

import AddRide from "./components/AddRide/AddRide";
import Home from "./components/Home/Home";
import Layout from "./components/Layout/Layout";
import layoutLoader from "./components/Layout/loader";
import LoadError from "./components/LoadError/LoadError";
import NotFound from "./components/NotFound/NotFound";
import Ride from "./components/Ride/Ride";
import rideLoader from "./components/Ride/loader";
import Rides from "./components/Rides/Rides";
import ridesLoader from "./components/Rides/loader";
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
          { path: "rides", element: <Rides />, loader: ridesLoader },
          { path: "rides/:rideId", element: <Ride />, loader: rideLoader },
          { path: "add", element: <AddRide /> },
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

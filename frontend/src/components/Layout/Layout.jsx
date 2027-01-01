import { useEffect } from "react";
import { Outlet, useRevalidator, useRouteLoaderData } from "react-router";
import TopNav from "../TopNav/TopNav";

export function useUser() {
  return useRouteLoaderData("layout");
}

const STALE_MINUTES = 5;

// Gets new activities when someone comes back to the page, because an app on a phone's home screen has no refresh button.
function useRefreshOnReturn() {
  const { revalidate } = useRevalidator();
  useEffect(() => {
    let leftAt = null;
    function onChange() {
      if (document.hidden) {
        leftAt = Date.now();
      } else if (leftAt && Date.now() - leftAt > STALE_MINUTES * 60_000) {
        revalidate();
      }
    }
    document.addEventListener("visibilitychange", onChange);
    return () => document.removeEventListener("visibilitychange", onChange);
  }, [revalidate]);
}

function Layout() {
  useRefreshOnReturn();
  return (
    <>
      <TopNav />
      <main className="page">
        <Outlet />
      </main>
    </>
  );
}

export default Layout;

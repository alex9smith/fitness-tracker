import { Outlet, useRouteLoaderData } from "react-router";
import TopNav from "../TopNav/TopNav";

export function useUser() {
  return useRouteLoaderData("layout");
}

function Layout() {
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

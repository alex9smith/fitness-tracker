import { NavLink } from "react-router";
import Icon from "../Icon/Icon";
import LoginNotice from "../LoginNotice/LoginNotice";

import "./TopNav.css";

const pages = [
  { to: "/", label: "Home", icon: "home" },
  { to: "/activities", label: "Activities", icon: "list" },
  { to: "/routes", label: "Routes", icon: "route" },
  // A phone only has space for six. Home links to the goals and settings too.
  { to: "/goals", label: "Goals", isOnPhone: false },
  { to: "/stats", label: "Stats", icon: "chart" },
  { to: "/equipment", label: "Equipment", icon: "equipment" },
  { to: "/add", label: "Add", icon: "add" },
  { to: "/settings", label: "Settings", isOnPhone: false },
];

function TopNav() {
  return (
    <>
      <header className="topnav">
        <span className="topnav-brand">
          <Icon name="activity" size={26} />
          Fitness tracker
        </span>
        <nav aria-label="Main">
          {pages.map(({ to, label }) => (
            <NavLink key={to} to={to} end={to === "/"} className="topnav-link">
              {label}
            </NavLink>
          ))}
        </nav>
        <a href="/cdn-cgi/access/logout" className="logout">
          Log out
        </a>
      </header>
      <LoginNotice />
      <nav aria-label="Main" className="tabbar">
        {pages
          .filter(({ isOnPhone = true }) => isOnPhone)
          .map(({ to, label, icon }) => (
            <NavLink key={to} to={to} end={to === "/"}>
              <Icon name={icon} size={22} />
              {label}
            </NavLink>
          ))}
      </nav>
    </>
  );
}

export default TopNav;

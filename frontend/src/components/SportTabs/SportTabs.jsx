import { Link, useLocation } from "react-router";
import { sports } from "../../services/sports";

// Links to the same page for each sport. With hasAll there is one for every sport together too.
function SportTabs({ keys, current, hasAll }) {
  const { pathname, search } = useLocation();
  const link = (key) => {
    const query = new URLSearchParams(search);
    if (key) {
      query.set("sport", key);
    } else {
      query.delete("sport");
    }
    return `${pathname}?${query}`;
  };
  return (
    <nav aria-label="Sport" className="row">
      {[...(hasAll ? [undefined] : []), ...keys].map((key) => (
        <Link
          key={key ?? "all"}
          to={link(key)}
          className={`button ${key === current ? "button-primary" : ""}`}
          aria-current={key === current ? "page" : undefined}
        >
          {key ? sports[key].name : "All sports"}
        </Link>
      ))}
    </nav>
  );
}

export default SportTabs;

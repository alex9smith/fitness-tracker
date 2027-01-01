const paths = {
  activity: "M2 12h5l3-8 4 16 3-8h5",
  add: "M12 5v14M5 12h14",
  bike: "M2 16a4 4 0 1 0 8 0a4 4 0 1 0-8 0M14 16a4 4 0 1 0 8 0a4 4 0 1 0-8 0M6 16l4-8h5l3 8M10 8l4 8h-8M15 8l-1-3h3M8.5 5.5h3",
  chart: "M4 20h16M7 16v-5M12 16V5M17 16V9",
  close: "M6 6l12 12M18 6L6 18",
  equipment: "M3 7v11h18v-2a4 4 0 0 0-4-4h-2l-4-5-2 2c-2 1-4 0-6-2M3 15h18M12 11l1.5-1.5",
  home: "M4 11l8-7 8 7v9h-5v-6H9v6H4z",
  list: "M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01",
  refresh: "M20 11a8 8 0 1 0-2 6M20 5v6h-6",
  route: "M4 18a2 2 0 1 0 4 0a2 2 0 1 0-4 0M16 6a2 2 0 1 0 4 0a2 2 0 1 0-4 0M8 18h8a3 3 0 0 0 0-6H8a3 3 0 0 1 0-6h8",
  run: "M13.5 4a1.7 1.7 0 1 0 3.4 0a1.7 1.7 0 1 0-3.4 0M6 10l4-3 4 2-3 5 4 3-1 5M10 15l-2 3H4M14 10l2 2h3",
  settings: "M4 7h10M18 7h2M4 17h2M10 17h10M14 7a2 2 0 1 0 4 0a2 2 0 1 0-4 0M6 17a2 2 0 1 0 4 0a2 2 0 1 0-4 0",
  target: "M3 12a9 9 0 1 0 18 0a9 9 0 1 0-18 0M8 12a4 4 0 1 0 8 0a4 4 0 1 0-8 0",
};

function Icon({ name, size = 18 }) {
  return (
    <svg
      aria-hidden="true"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      style={{ flex: "none" }}
    >
      <path d={paths[name]} />
    </svg>
  );
}

export default Icon;

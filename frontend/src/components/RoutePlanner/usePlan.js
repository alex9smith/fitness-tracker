import { useEffect, useRef, useState } from "react";
import { apiClient } from "../../services/apiClient";

// Keeps the way between the waypoints up to date. It asks for one plan at a time, so changes made in the meantime only
// lead to one more. The plan stays as it was during that, and when there's an error.
export function usePlan(sport, waypoints, savedPlan) {
  const [state, setState] = useState({ plan: savedPlan, isCurrent: true });
  const wanted = useRef(null);
  const isBusy = useRef(false);
  const planned = useRef({ sport, waypoints });

  async function update() {
    if (isBusy.current) {
      return;
    }
    isBusy.current = true;
    while (wanted.current && wanted.current !== planned.current) {
      const request = wanted.current;
      let result;
      if (request.waypoints.length < 2) {
        result = { plan: null, isCurrent: true };
      } else {
        result = await apiClient
          .planRoute(request.sport, request.waypoints)
          .then(
            (plan) => ({ plan, isCurrent: true }),
            (error) => ({ error: error.message, isCurrent: false })
          );
      }
      planned.current = request;
      if (wanted.current === request) {
        setState((current) => ({ plan: current.plan, ...result }));
      }
    }
    isBusy.current = false;
  }

  useEffect(() => {
    const isSame =
      planned.current.sport === sport &&
      planned.current.waypoints === waypoints;
    wanted.current = isSame ? planned.current : { sport, waypoints };
    if (!isSame || isBusy.current) {
      setState(({ plan }) => ({ plan, isCurrent: false }));
      update();
    }
    return () => {
      wanted.current = null;
    };
  }, [sport, waypoints]);

  function retry() {
    planned.current = {};
    setState(({ plan }) => ({ plan, isCurrent: false }));
    update();
  }

  return { ...state, isPlanning: !state.isCurrent && !state.error, retry };
}

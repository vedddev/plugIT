import { useEffect, useState } from "react";
import { api } from "../services/api";

export type GatewayHealth = "checking" | "online" | "offline";

/** Asks the gateway every 30 seconds whether it is running. */
export function useGatewayHealth(): GatewayHealth {
  const [health, setHealth] = useState<GatewayHealth>("checking");
  useEffect(() => {
    let live = true;
    const check = () =>
      api.health().then(() => live && setHealth("online")).catch(() => live && setHealth("offline"));
    void check();
    const timer = window.setInterval(check, 30000);
    return () => { live = false; window.clearInterval(timer); };
  }, []);
  return health;
}

// "lights off" and "boring mode".
//
// Lights follow the clock until you flip the switch: paper by day, night
// palette from 9pm to 7am. A flip is remembered. Boring mode hides the pen
// notes in the margin. Both are applied as classes on <body>, which the CSS
// tokens read. ?lights=on|off and ?boring in the URL override (for screenshots).
import { useCallback, useEffect, useState } from "react";

export type Lights = "on" | "off";
const NIGHT_FROM = 21, NIGHT_UNTIL = 7;

export const lightsByClock = (hour: number): Lights =>
  hour >= NIGHT_FROM || hour < NIGHT_UNTIL ? "off" : "on";

function initial(): { lights: Lights; boring: boolean } {
  const url = new URLSearchParams(location.search);
  const urlLights = url.get("lights");
  const saved = localStorage.getItem("lights");
  const lights =
    urlLights === "on" || urlLights === "off" ? urlLights
    : saved === "on" || saved === "off" ? saved
    : lightsByClock(new Date().getHours());
  const boring = url.has("boring") || localStorage.getItem("boring") === "1";
  return { lights, boring };
}

export function useAppearance() {
  const [state, setState] = useState(initial);

  useEffect(() => {
    document.body.classList.toggle("dark", state.lights === "off");
    document.body.classList.toggle("boring", state.boring);
  }, [state]);

  const toggleLights = useCallback(() => {
    setState(s => {
      const lights: Lights = s.lights === "on" ? "off" : "on";
      localStorage.setItem("lights", lights);
      return { ...s, lights };
    });
  }, []);

  const toggleBoring = useCallback(() => {
    setState(s => {
      localStorage.setItem("boring", s.boring ? "0" : "1");
      return { ...s, boring: !s.boring };
    });
  }, []);

  // psst: press L
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const typing = e.target instanceof HTMLElement && e.target.closest("input, select, textarea");
      if (e.key.toLowerCase() === "l" && !e.metaKey && !e.ctrlKey && !typing) toggleLights();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [toggleLights]);

  return { ...state, toggleLights, toggleBoring };
}

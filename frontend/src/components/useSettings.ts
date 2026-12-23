"use client";

import { useEffect, useState } from "react";

import { getSettings, ShopSettings } from "@/lib/api";

const REFRESH_MS = 60_000; // the shop can open or close while the page is open

/** The shop's order settings. The Orders tab and the Hours tab share them. */
export function useSettings(slug: string, adminKey: string | null) {
  const [settings, setSettings] = useState<ShopSettings | null>(null); // null = still loading

  useEffect(() => {
    if (!adminKey) return;
    let active = true;
    const load = () =>
      getSettings(slug, adminKey)
        .then((found) => active && setSettings(found))
        .catch(() => {}); // keep the old settings, and try again in a minute
    load();
    const timer = setInterval(load, REFRESH_MS);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [slug, adminKey]);

  return { settings, setSettings };
}

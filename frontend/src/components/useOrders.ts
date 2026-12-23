"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { getOrders, OwnerOrder } from "@/lib/api";

const REFRESH_MS = 10_000; // ask the server for new orders every 10 seconds

/** Two short notes, made by the browser itself (no sound file needed). */
function ding(audio: AudioContext) {
  [880, 1175].forEach((frequency, index) => {
    const start = audio.currentTime + index * 0.18;
    const note = audio.createOscillator();
    const volume = audio.createGain();
    note.frequency.value = frequency;
    volume.gain.setValueAtTime(0.3, start);
    volume.gain.exponentialRampToValueAtTime(0.001, start + 0.4);
    note.connect(volume).connect(audio.destination);
    note.start(start);
    note.stop(start + 0.4);
  });
}

/**
 * The shop's orders, always fresh. It lives in the dashboard (not in the Orders tab),
 * so the badge and the sound also work while the owner is editing the menu.
 */
export function useOrders(slug: string, adminKey: string | null) {
  const [orders, setOrders] = useState<OwnerOrder[] | null>(null); // null = still loading
  const [error, setError] = useState<string | null>(null);
  const [soundOn, setSoundOn] = useState(false);
  const audio = useRef<AudioContext | null>(null);
  const seen = useRef<Set<number> | null>(null); // order ids we already know

  const refresh = useCallback(async () => {
    if (!adminKey) return;
    try {
      const fresh = await getOrders(slug, adminKey);
      const isNew = fresh.some((order) => order.status === "waiting" && seen.current && !seen.current.has(order.id));
      if (isNew && audio.current) ding(audio.current);
      seen.current = new Set(fresh.map((order) => order.id));
      setOrders(fresh);
      setError(null);
    } catch {
      setError("Can't load new orders right now. Trying again…");
    }
  }, [slug, adminKey]);

  useEffect(() => {
    if (!adminKey) return;
    const first = setTimeout(refresh, 0);
    const timer = setInterval(refresh, REFRESH_MS);
    return () => {
      clearTimeout(first);
      clearInterval(timer);
    };
  }, [adminKey, refresh]);

  const newCount = adminKey ? (orders ?? []).filter((order) => order.status === "waiting").length : 0;

  // "(2) Pearl" in the browser tab, so the owner sees new orders from another tab.
  useEffect(() => {
    const plain = document.title.replace(/^\(\d+\) /, "");
    document.title = newCount > 0 ? `(${newCount}) ${plain}` : plain;
  }, [newCount]);

  /** LEARN: browsers only allow sound after a click, so the owner must press a button once. */
  function toggleSound() {
    if (soundOn) {
      void audio.current?.close();
      audio.current = null;
    } else {
      audio.current = new AudioContext();
      ding(audio.current); // so the owner hears what it sounds like
    }
    setSoundOn(!soundOn);
  }

  return { orders, error, refresh, newCount, soundOn, toggleSound };
}

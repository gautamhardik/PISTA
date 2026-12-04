"use client";

import { DEMO_MODE } from "@/lib/api";

export function DemoBanner() {
  if (!DEMO_MODE) return null;
  return (
    <div
      role="status"
      className="fixed top-0 left-[60px] right-0 z-50 bg-amber-500/90 text-[#07080a] text-[11px] font-mono font-bold text-center py-1 px-3"
    >
      Demo mode: showing sample data, not live model output
    </div>
  );
}

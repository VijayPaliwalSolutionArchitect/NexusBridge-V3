"use client";

import * as React from "react";
import { motion } from "framer-motion";

export function Logo({ size = 32 }: { size?: number }) {
  return (
    <div className="inline-flex items-center gap-3 group select-none">
      <motion.div
        whileHover={{ scale: 1.05, rotate: 5 }}
        whileTap={{ scale: 0.95 }}
        className="relative flex items-center justify-center rounded-xl bg-gradient-to-tr from-blue-600 via-indigo-600 to-cyan-500 shadow-md shadow-blue-500/25 p-0.5"
        style={{ width: size, height: size }}
      >
        {/* Animated ambient glow ring */}
        <div className="absolute inset-0 rounded-xl bg-gradient-to-tr from-blue-500 to-cyan-400 opacity-40 blur-md group-hover:opacity-80 transition-opacity" />

        {/* Inner geometric core */}
        <div className="relative w-full h-full rounded-[10px] bg-surface flex items-center justify-center overflow-hidden">
          <div className="absolute inset-0 bg-gradient-to-br from-blue-500/20 to-transparent" />
          <motion.div
            animate={{ rotate: 360 }}
            transition={{ duration: 20, repeat: Infinity, ease: "linear" }}
            className="absolute w-3/4 h-3/4 border border-cyan-400/40 rounded-sm rotate-45"
          />
          <motion.div
            animate={{ rotate: -360 }}
            transition={{ duration: 15, repeat: Infinity, ease: "linear" }}
            className="absolute w-1/2 h-1/2 border border-blue-400/60 rounded-sm -rotate-45"
          />
          <span className="relative z-10 w-2 h-2 rounded-full bg-cyan-400 shadow-sm shadow-cyan-300" />
        </div>
      </motion.div>

      <div className="flex flex-col">
        <div className="flex items-center gap-1.5 leading-none">
          <span className="text-base font-bold tracking-tight text-fg-strong group-hover:text-white transition-colors">
            NexusBridge
          </span>
          <span className="inline-flex items-center rounded-md bg-gradient-to-r from-blue-500/20 to-cyan-500/20 border border-blue-500/30 px-1.5 py-0.5 text-[10px] font-bold text-cyan-400 tracking-wider">
            V3
          </span>
        </div>
        <span className="text-[10px] font-medium text-fg-muted tracking-wide mt-0.5">
          Enterprise Dual-Runtime
        </span>
      </div>
    </div>
  );
}

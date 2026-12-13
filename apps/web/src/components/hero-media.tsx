"use client";

import { useState } from "react";
import Link from "next/link";
import { ArrowRight, CirclePlay, ImageIcon, Play } from "lucide-react";
import { motion, useReducedMotion } from "motion/react";

export function HeroMedia() {
  const [unavailable, setUnavailable] = useState(false);
  const reduceMotion = useReducedMotion();

  return <motion.div className="hero-media" initial={reduceMotion ? false : { opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.55 }}>
    <div className="media-orbit" aria-hidden="true" />
    <div className="preview-window">
      <div className="preview-topbar"><span className="window-dots" aria-hidden="true"><i /><i /><i /></span><span>Workflow preview</span><span className="preview-label">Illustrative</span></div>
      <div className="preview-content">
        <div className="preview-sidebar" aria-hidden="true"><span className="sidebar-mark" /><span /><span /><span /></div>
        <div className="preview-main">
          <p className="preview-title">A clear path from idea to model</p>
          <div className="preview-progress" aria-label="Illustrative workflow steps"><span>Describe</span><span>Collect</span><span>Train</span><span>Compare</span></div>
          <div className="preview-lower">
            <div className="preview-rows"><div><ImageIcon size={19} aria-hidden="true" /><span>Class descriptions</span></div><div><span className="fake-line" /><span className="fake-line short" /></div><div><span className="fake-line" /><span className="fake-line short" /></div></div>
            <div className="preview-poster"><CirclePlay size={55} strokeWidth={1.5} aria-hidden="true" /><span>Demo video pending</span></div>
          </div>
        </div>
      </div>
      <div className="preview-controls">
        <button type="button" onClick={() => setUnavailable(true)} aria-label="Play preview video"><Play size={17} fill="currentColor" aria-hidden="true" /> Play preview</button>
        <span>Video will be added by the owner</span>
      </div>
    </div>
    {unavailable && <div className="media-fallback" role="status">The video is not available yet. <Link href="/#demo">Explore the guest demo <ArrowRight size={15} aria-hidden="true" /></Link></div>}
  </motion.div>;
}

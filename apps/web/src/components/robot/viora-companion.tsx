"use client";

import { Canvas, useFrame, useLoader } from "@react-three/fiber";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { Suspense, useEffect, useMemo, useRef, useState } from "react";
import { usePathname } from "next/navigation";
import { vioraEvents, VioraController, vioraClips } from "./viora-controller";

type RobotState = { index: number; face: number; label: string };
const initial: RobotState = { index: 0, face: 0, label: "Idle" };
const reactions: Record<string, RobotState> = {
  welcome: { index: 2, face: 0, label: "Welcome" },
  think: { index: 3, face: 3, label: "Thinking" },
  point: { index: 4, face: 2, label: "A hint for this page" },
  celebrate: { index: 11, face: 5, label: "Nice work" },
  concern: { index: 12, face: 7, label: "Something needs attention" },
  sleep: { index: 13, face: 6, label: "Resting" },
  dance: { index: 14, face: 1, label: "Dancing" },
};

function Character({ state, reduced }: { state: RobotState; reduced: boolean }) {
  const gltf = useLoader(GLTFLoader, "/robot/viora.glb");
  const controller = useMemo(() => new VioraController(gltf), [gltf]);
  const lastBlink = useRef(0);
  const blinking = useRef(false);
  useEffect(() => { controller.play(state.index); }, [controller, state.index]);
  useFrame(({ clock }, delta) => {
    if (!reduced && clock.elapsedTime - lastBlink.current > 3.8) {
      blinking.current = true;
      lastBlink.current = clock.elapsedTime;
      window.setTimeout(() => { blinking.current = false; }, 140);
    }
    controller.update(Math.min(delta, 0.05), state.face, blinking.current);
  });
  return <primitive object={gltf.scene} position={[0, -43, 0]} scale={0.83} />;
}

function Model({ state, reduced }: { state: RobotState; reduced: boolean }) {
  return <Canvas camera={{ position: [0, 58, 225], fov: 34, near: 1, far: 600 }} dpr={[1, 1.5]} gl={{ alpha: true, antialias: true }}>
    <hemisphereLight intensity={1.7} />
    <directionalLight position={[-4, 6, 6]} intensity={2.1} />
    <directionalLight position={[4, 2, -3]} color="#99ccff" intensity={2} />
    <Suspense fallback={null}><Character state={state} reduced={reduced} /></Suspense>
  </Canvas>;
}

export function VioraCompanion() {
  const pathname = usePathname();
  const [visible, setVisible] = useState(true);
  const [open, setOpen] = useState(false);
  const [reduced, setReduced] = useState(false);
  const [state, setState] = useState(initial);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const hideTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    const storedVisible = localStorage.getItem("viora-visible");
    const storedReduced = localStorage.getItem("viora-reduced-motion");
    const init = window.setTimeout(() => {
      if (storedVisible !== null) setVisible(storedVisible === "true");
      setReduced(storedReduced === "true" || window.matchMedia("(prefers-reduced-motion: reduce)").matches);
    }, 0);
    return () => window.clearTimeout(init);
  }, []);

  useEffect(() => {
    const pageReaction = pathname === "/" ? reactions.welcome : pathname.includes("projects/new") ? reactions.point : initial;
    const transition = window.setTimeout(() => setState(pageReaction), 0);
    timer.current = setTimeout(() => setState(initial), pageReaction.index === 0 ? 1 : 3500);
    return () => { window.clearTimeout(transition); if (timer.current) clearTimeout(timer.current); };
  }, [pathname]);

  useEffect(() => {
    const onEvent = (event: Event) => {
      const name = (event as CustomEvent<unknown>).detail;
      if (typeof name !== "string" || !(name in vioraEvents)) return;
      const index = vioraEvents[name];
      const clip = vioraClips[index] ?? "R01_Idle";
      const next = clip.includes("Celebrate") ? reactions.celebrate : clip.includes("Concern") ? reactions.concern : clip.includes("Sleep") ? reactions.sleep : clip.includes("Think") ? reactions.think : { index, face: 0, label: name };
      setState(next);
      if (timer.current) clearTimeout(timer.current);
      timer.current = setTimeout(() => setState(initial), 4200);
    };
    window.addEventListener("viora:event", onEvent);
    return () => window.removeEventListener("viora:event", onEvent);
  }, []);

  useEffect(() => {
    function onVisibility() { if (document.hidden && timer.current) clearTimeout(timer.current); }
    document.addEventListener("visibilitychange", onVisibility);
    return () => document.removeEventListener("visibilitychange", onVisibility);
  }, []);

  useEffect(() => () => { if (hideTimer.current) clearTimeout(hideTimer.current); }, []);

  if (!visible) return <button className="viora-restore" type="button" onClick={() => { setVisible(true); localStorage.setItem("viora-visible", "true"); }} aria-label="Show Viora robot companion">Show Viora</button>;

  return <aside className="viora-dock" aria-label="Viora robot companion">
    <div className="viora-stage" aria-hidden="true"><Model state={state} reduced={reduced} /></div>
    <button className="viora-trigger" type="button" aria-expanded={open} aria-label={`Viora companion. ${state.label}. ${open ? "Close" : "Open"} companion controls`} onClick={() => setOpen((value) => !value)}>
      <span className="viora-status" aria-hidden="true" />
      <span className="viora-caption">{state.label}</span>
    </button>
    {open && <section className="viora-menu" aria-label="Viora controls">
      <div className="viora-menu-head"><div><strong>Viora</strong><p>Robot companion</p></div><button type="button" onClick={() => setOpen(false)} aria-label="Close Viora controls">×</button></div>
      <div className="viora-actions">
        <button type="button" onClick={() => setState(reactions.welcome)}>Wave hello</button>
        <button type="button" onClick={() => setState(reactions.dance)}>Dance</button>
        <button type="button" onClick={() => setState(reactions.sleep)}>Nap</button>
      </div>
      <label className="viora-setting"><input type="checkbox" checked={reduced} onChange={(event) => { setReduced(event.target.checked); localStorage.setItem("viora-reduced-motion", String(event.target.checked)); }} /> Reduce motion</label>
      <button className="viora-hide" type="button" onClick={() => { setOpen(false); setVisible(false); localStorage.setItem("viora-visible", "false"); }}>Hide companion</button>
    </section>}
  </aside>;
}

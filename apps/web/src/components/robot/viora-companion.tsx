"use client";

import { Canvas, useFrame, useLoader } from "@react-three/fiber";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { CSSProperties, PointerEvent as ReactPointerEvent } from "react";
import { usePathname } from "next/navigation";
import { clipIndex, vioraClips, vioraEvents, VioraController } from "./viora-controller";

type RobotState = { index: number; face: number; label: string; eyesClosed?: boolean };
const initial: RobotState = { index: 0, face: 0, label: "Idle" };
const reactions: Record<string, RobotState> = {
  welcome: { index: clipIndex("R03_Welcome"), face: 1, label: "Welcome" },
  hover: { index: clipIndex("R02_Hover"), face: 2, label: "Curious" },
  think: { index: clipIndex("R04_Think"), face: 3, label: "Thinking" },
  point: { index: clipIndex("R05_Point"), face: 2, label: "A hint for this page" },
  search: { index: clipIndex("R06_Search"), face: 2, label: "Searching" },
  photo: { index: clipIndex("R07_Photograph"), face: 2, label: "Inspecting photos" },
  sort: { index: clipIndex("R08_Sort"), face: 3, label: "Sorting" },
  code: { index: clipIndex("R09_Type"), face: 3, label: "Working" },
  run: { index: clipIndex("R10_Run"), face: 5, label: "Training" },
  analyse: { index: clipIndex("R11_Analyse"), face: 3, label: "Analysing" },
  celebrate: { index: clipIndex("R12_Celebrate"), face: 10, label: "Nice work" },
  concern: { index: clipIndex("R13_Concern"), face: 7, label: "Something needs attention" },
  sleep: { index: clipIndex("R14_Sleep"), face: 6, label: "Resting" },
  dance: { index: clipIndex("R15_Dance"), face: 5, label: "Dancing" },
  coffee: { index: clipIndex("R16_Coffee"), face: 1, label: "Coffee break" },
  football: { index: clipIndex("R17_Kick"), face: 5, label: "Playing" },
  peek: { index: clipIndex("R18_Peek"), face: 2, label: "Peekaboo" },
  fly: { index: clipIndex("R19_Fly"), face: 5, label: "Flying" },
  rest: { index: clipIndex("R20_Rest"), face: 0, label: "Resting" },
  collect: { index: clipIndex("R21_Collect"), face: 2, label: "Collecting" },
  clean: { index: clipIndex("R22_Clean"), face: 3, label: "Cleaning" },
  download: { index: clipIndex("R24_Download"), face: 5, label: "Delivering" },
  repair: { index: clipIndex("R25_Repair"), face: 3, label: "Repairing" },
  sit: { index: clipIndex("R26_Sit"), face: 0, label: "Observing" },
  recline: { index: clipIndex("R27_Recline"), face: 6, label: "Relaxing" },
};

const pageModes: Array<[RegExp, keyof typeof reactions]> = [
  [/^\/$/, "welcome"], [/features|how-it-works|architectures/, "hover"], [/faq/, "think"],
  [/contact/, "point"], [/docs/, "sit"], [/privacy|terms|cookies/, "rest"],
  [/login|register|verify-email/, "welcome"], [/forgot-password/, "concern"], [/reset-password/, "hover"],
  [/projects\/new/, "point"], [/projects\?.*search/, "search"], [/dashboard\/projects$/, "hover"],
  [/models\//, "analyse"], [/notifications/, "hover"], [/settings|profile/, "sit"], [/admin/, "code"], [/offline/, "concern"],
];

const playfulModes: Array<keyof typeof reactions> = ["coffee", "football", "dance", "peek", "sit", "recline", "fly"];
const cursor = { x: 0, y: 0 };

function Character({ state, reduced, paused }: { state: RobotState; reduced: boolean; paused: boolean }) {
  const gltf = useLoader(GLTFLoader, "/robot/viora.glb");
  const controller = useMemo(() => new VioraController(gltf), [gltf]);
  const lastBlink = useRef(0);
  const blinking = useRef(false);
  const blinkTimer = useRef<number | null>(null);
  useEffect(() => () => { if (blinkTimer.current) clearTimeout(blinkTimer.current); }, []);
  useEffect(() => { controller.play(state.index); }, [controller, state.index]);
  useEffect(() => { controller.setPaused(paused, reduced); }, [controller, paused, reduced]);
  useFrame(({ clock }, delta) => {
    if (!reduced && clock.elapsedTime - lastBlink.current > 3.8) {
      blinking.current = true;
      lastBlink.current = clock.elapsedTime;
      if (blinkTimer.current) clearTimeout(blinkTimer.current);
      blinkTimer.current = window.setTimeout(() => { blinking.current = false; blinkTimer.current = null; }, 140);
    }
    controller.update(Math.min(delta, 0.05), state.face, blinking.current, state.eyesClosed);
    controller.followPointer(cursor.x, cursor.y, delta);
  });
  return <primitive object={gltf.scene} position={[0, -43, 0]} scale={0.83} />;
}

function Model({ state, reduced, paused }: { state: RobotState; reduced: boolean; paused: boolean }) {
  const [hidden, setHidden] = useState(false);
  useEffect(() => {
    const update = () => setHidden(document.hidden);
    document.addEventListener("visibilitychange", update);
    return () => document.removeEventListener("visibilitychange", update);
  }, []);
  return <Canvas frameloop={paused || hidden ? "never" : "always"} camera={{ position: [0, 58, 225], fov: 34, near: 1, far: 600 }} dpr={[1, 1.25]} gl={{ alpha: true, antialias: false }}>
    <hemisphereLight intensity={1.7} />
    <directionalLight position={[-4, 6, 6]} intensity={2.1} />
    <directionalLight position={[4, 2, -3]} color="#99ccff" intensity={2} />
    <Suspense fallback={null}><Character state={state} reduced={reduced} paused={paused} /></Suspense>
  </Canvas>;
}

export function VioraCompanion() {
  const pathname = usePathname();
  const [visible, setVisible] = useState(true);
  const [reduced, setReduced] = useState(false);
  const [systemReduced, setSystemReduced] = useState(false);
  const [dock, setDock] = useState({ left: 12, top: 0 });
  const [state, setState] = useState(initial);
  const [paused, setPaused] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const idleTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const playTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const roamTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const lockUntil = useRef(0);
  const activePriority = useRef(0);
  const activityAt = useRef(0);
  const wave = useRef({ anchor: 0, direction: 0, last: 0, turns: 0 });
  const scrollSection = useRef("");
  const lastTap = useRef(0);
  const motionReduced = reduced || systemReduced;

  const contextualState = useCallback(() => {
    const match = pageModes.find(([pattern]) => pattern.test(pathname));
    return match ? reactions[match[1]] : initial;
  }, [pathname]);

  const transition = useCallback((next: RobotState, priority: number, duration = 4200) => {
    const now = Date.now();
    if (now < lockUntil.current && priority < activePriority.current) return;
    activePriority.current = priority;
    lockUntil.current = duration === 0 ? Number.POSITIVE_INFINITY : now + duration;
    setState(next);
    if (timer.current) clearTimeout(timer.current);
    if (duration > 0) timer.current = setTimeout(() => {
      lockUntil.current = 0; activePriority.current = 0;
      setState(contextualState());
    }, duration);
  }, [contextualState]);

  useEffect(() => {
    const storedReduced = localStorage.getItem("viora-reduced-motion");
    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    const init = window.setTimeout(() => {
      setReduced(storedReduced === "true" || document.documentElement.dataset.reducedMotion === "true");
      setSystemReduced(media.matches);
    }, 0);
    const onMotionChange = (event: MediaQueryListEvent) => setSystemReduced(event.matches);
    const onPreferenceChange = () => setReduced(document.documentElement.dataset.reducedMotion === "true");
    media.addEventListener("change", onMotionChange);
    window.addEventListener("image-automl-reduced-motion-change", onPreferenceChange);
    return () => { window.clearTimeout(init); media.removeEventListener("change", onMotionChange); window.removeEventListener("image-automl-reduced-motion-change", onPreferenceChange); };
  }, []);

  useEffect(() => {
    const pageReaction = contextualState();
    const navigate = window.setTimeout(() => transition(pageReaction, 2, 3600), 0);
    return () => window.clearTimeout(navigate);
  }, [contextualState, transition]);

  useEffect(() => {
    const onEvent = (event: Event) => {
      const detail = (event as CustomEvent<unknown>).detail;
      const payload = typeof detail === "string" ? { name: detail } : detail && typeof detail === "object" ? detail as { name?: unknown; priority?: unknown; durationMs?: unknown } : null;
      if (!payload || typeof payload.name !== "string") return;
      const name = payload.name;
      const clip = vioraEvents[name] ?? (vioraClips.includes(name) ? name : undefined);
      if (!clip) return;
      const index = clipIndex(clip);
      const matching = Object.values(reactions).find((reaction) => reaction.index === index);
      const eyesClosed = name === "Password entry" || name === "Password visible";
      const expression = eyesClosed ? 0 : name.toLowerCase().includes("fail") || name === "Error" ? 7 : name.toLowerCase().includes("success") ? 10 : matching?.face ?? 2;
      const label = matching?.label ?? name;
      const operation = ["Processing", "Training queued", "Analysis started", "Retrying", "Assistant processing"].includes(name);
      const priority = typeof payload.priority === "number" ? Math.min(5, Math.max(1, payload.priority)) : name === "Error" || name === "Offline" || name === "Image rejected" ? 5 : operation || name.startsWith("Password entry") || ["Results ready", "Partial results", "Success", "Project submitted", "Download ready", "Prediction complete", "Assistant response", "Inactive", "Online"].includes(name) ? 4 : 3;
      const duration = typeof payload.durationMs === "number" ? Math.max(0, Math.min(payload.durationMs, 120_000)) : operation ? 0 : 4800;
      transition({ index, face: expression, label, eyesClosed }, priority, duration);
    };
    const onFocus = (event: FocusEvent) => {
      const target = event.target;
      if (target instanceof HTMLInputElement && target.type === "password") window.dispatchEvent(new CustomEvent("viora:event", { detail: { name: "Password entry", priority: 4, durationMs: 0 } }));
      const toggle = target instanceof HTMLElement ? target.closest<HTMLButtonElement>("button[aria-label^='Show password'],button[aria-label^='Hide password']") : null;
      if (toggle?.getAttribute("aria-label")?.startsWith("Show password")) window.dispatchEvent(new CustomEvent("viora:event", { detail: { name: "Password visible", priority: 4, durationMs: 0 } }));
    };
    const onBlur = (event: FocusEvent) => {
      const target = event.target;
      if (target instanceof HTMLInputElement && target.type === "password") window.dispatchEvent(new CustomEvent("viora:event", { detail: { name: "Password entry complete", priority: 4, durationMs: 1200 } }));
    };
    const onFaqClick = (event: MouseEvent) => {
      const summary = event.target instanceof Element ? event.target.closest(".faq-list summary") : null;
      if (summary) window.setTimeout(() => { if (summary.parentElement instanceof HTMLDetailsElement && summary.parentElement.open) window.dispatchEvent(new CustomEvent("viora:event", { detail: { name: "FAQ expanded", priority: 3 } })); }, 0);
    };
    window.addEventListener("viora:event", onEvent);
    document.addEventListener("focusin", onFocus, true);
    document.addEventListener("focusout", onBlur, true);
    document.addEventListener("click", onFaqClick, true);
    return () => { window.removeEventListener("viora:event", onEvent); document.removeEventListener("focusin", onFocus, true); document.removeEventListener("focusout", onBlur, true); document.removeEventListener("click", onFaqClick, true); };
  }, [transition]);

  useEffect(() => {
    const emit = (name: string, priority = 3, durationMs?: number) => window.dispatchEvent(new CustomEvent("viora:event", { detail: { name, priority, durationMs } }));
    const classifyPath = () => pathname.includes("register") ? "Registration started" : pathname.includes("forgot-password") ? "Recovery requested" : pathname.includes("reset-password") ? "Password reset started" : pathname.includes("login") ? "Login started" : pathname.includes("verify-email") ? "Verification requested" : undefined;
    const onSubmit = (event: Event) => {
      const form = event.target instanceof HTMLFormElement ? event.target : null;
      if (!form) return;
      const pathEvent = classifyPath();
      if (pathEvent) emit(pathEvent, 3, 1800);
      else if (pathname.includes("projects/new")) emit("Requirements editing", 3, 0);
    };
    const observer = new MutationObserver((mutations) => {
      for (const mutation of mutations) {
        const target = mutation.target instanceof Element ? mutation.target : mutation.target.parentElement;
        const statusRegion = target?.closest("[role='alert'],[aria-live],.app-error,.auth-message");
        if (!(statusRegion instanceof Element)) continue;
        const text = statusRegion.textContent?.trim().toLowerCase() ?? "";
        if (!text || text.length > 500) continue;
        if (/error|failed|invalid|unavailable|could not|denied/.test(text)) { emit("Error", 5, 3200); continue; }
        if (/success|verified|updated|sent|completed|ready|welcome/.test(text)) emit("Success", 4, 3000);
      }
    });
    document.addEventListener("submit", onSubmit, true);
    observer.observe(document.body, { subtree: true, childList: true, characterData: true });
    return () => { document.removeEventListener("submit", onSubmit, true); observer.disconnect(); };
  }, [pathname]);

  useEffect(() => {
    const onVisibility = () => { if (document.hidden) { if (idleTimer.current) clearTimeout(idleTimer.current); if (playTimer.current) clearTimeout(playTimer.current); } else { scheduleIdle(); schedulePlay(); } };
    const onActivity = () => {
      if (paused) return;
      const now = Date.now();
      if (now - activityAt.current < 900) return;
      activityAt.current = now;
      if (state.label === "Sleeping" || state.label === "Resting") {
        lockUntil.current = 0; activePriority.current = 0;
        if (timer.current) clearTimeout(timer.current);
        transition({ index: clipIndex("R03_Welcome"), face: 9, label: "Awake" }, 3, 2400);
      }
      scheduleIdle();
    };
    const onPointerMove = (event: PointerEvent) => {
      cursor.x = (event.clientX / Math.max(1, window.innerWidth)) * 2 - 1;
      cursor.y = 1 - (event.clientY / Math.max(1, window.innerHeight)) * 2;
      if (event.buttons || event.pointerType === "touch" || motionReduced) return;
      const now = Date.now();
      const x = event.clientX / Math.max(1, window.innerWidth);
      const current = wave.current;
      if (now - current.last > 1200) { current.anchor = x; current.direction = 0; current.turns = 0; current.last = now; return; }
      const delta = x - current.anchor;
      if (Math.abs(delta) < 0.12) return;
      const direction = Math.sign(delta);
      if (current.direction && direction !== current.direction) current.turns += 1;
      current.direction = direction; current.anchor = x; current.last = now;
      if (current.turns >= 4 && !lockUntil.current) {
        current.turns = 0;
        transition({ index: clipIndex("R03_Welcome"), face: 1, label: "Waving hello" }, 3, 2800);
      }
    };
    const onScroll = () => {
      if (pathname !== "/" || lockUntil.current > Date.now()) return;
      const sections = ["home", "features", "how-it-works", "architectures", "faq"];
      const point = document.elementFromPoint(Math.max(8, window.innerWidth * 0.55), Math.max(8, window.innerHeight * 0.45));
      const section = point?.closest("section[id]")?.id;
      if (!section || !sections.includes(section) || scrollSection.current === section) return;
      scrollSection.current = section;
      const mode: keyof typeof reactions = section === "how-it-works" ? "collect" : section === "architectures" ? "code" : section === "faq" ? "think" : section === "features" ? "hover" : "welcome";
      transition(reactions[mode], 2, 2600);
    };
    const scheduleIdle = () => {
      if (idleTimer.current) clearTimeout(idleTimer.current);
      if (paused || document.hidden || lockUntil.current === Number.POSITIVE_INFINITY) return;
      const elapsed = Date.now() - activityAt.current;
      const delay = elapsed < 12_000 ? 12_000 - elapsed : elapsed < 30_000 ? 30_000 - elapsed : elapsed < 35_000 ? 35_000 - elapsed : 45_000;
      idleTimer.current = setTimeout(() => {
        const idle = Date.now() - activityAt.current;
        if (idle >= 35_000 && !lockUntil.current) transition(reactions.sleep, 1, 0);
        else if (idle >= 30_000 && !lockUntil.current) transition({ ...reactions.recline, face: 6, label: "Getting sleepy" }, 1, 0);
        else if (idle >= 12_000 && !lockUntil.current) transition(reactions.hover, 1, 0);
        scheduleIdle();
      }, delay);
    };
    const schedulePlay = () => {
      if (playTimer.current) clearTimeout(playTimer.current);
      if (paused || motionReduced || document.hidden) return;
      const delay = 20_000 + Math.random() * 25_000;
      playTimer.current = setTimeout(() => {
        if (!lockUntil.current && Date.now() - activityAt.current > 12_000) {
          const mode = playfulModes[Math.floor(Math.random() * playfulModes.length)];
          transition(reactions[mode], 1, 5000);
        }
        schedulePlay();
      }, delay);
    };
    activityAt.current = Date.now();
    const activityEvents = ["pointermove", "pointerdown", "keydown", "wheel", "touchstart"] as const;
    activityEvents.forEach((type) => window.addEventListener(type, onActivity, { passive: true }));
    window.addEventListener("pointermove", onPointerMove, { passive: true });
    window.addEventListener("scroll", onScroll, { passive: true });
    document.addEventListener("visibilitychange", onVisibility);
    scheduleIdle(); schedulePlay();
    return () => {
      activityEvents.forEach((type) => window.removeEventListener(type, onActivity));
      window.removeEventListener("pointermove", onPointerMove);
      window.removeEventListener("scroll", onScroll);
      document.removeEventListener("visibilitychange", onVisibility);
      if (idleTimer.current) clearTimeout(idleTimer.current);
      if (playTimer.current) clearTimeout(playTimer.current);
    };
  }, [motionReduced, pathname, paused, state.label, transition]);

  useEffect(() => {
    if (paused || motionReduced) return;
    const interval = 20_000 + Math.random() * 20_000;
    roamTimer.current = setTimeout(() => {
      const width = window.innerWidth;
      const height = window.innerHeight;
      const desktop = width > 680;
      const choices = desktop ? [{ left: 12, top: Math.max(12, height - 250) }, { left: Math.min(150, width - 140), top: Math.max(12, height - 235) }] : [{ left: 4, top: Math.max(8, height - 155) }, { left: Math.min(84, width - 100), top: Math.max(8, height - 150) }];
      const safe = choices.filter((candidate) => {
        const box = { left: candidate.left, right: candidate.left + (desktop ? 174 : 94), top: candidate.top, bottom: candidate.top + (desktop ? 218 : 124) };
        return !Array.from(document.querySelectorAll("a,button,input,textarea,select,[role=dialog],header,nav,.app-sidebar,.assistant-launcher"))
          .some((element) => { const rect = element.getBoundingClientRect(); return rect.width > 0 && rect.height > 0 && box.left < rect.right && box.right > rect.left && box.top < rect.bottom && box.bottom > rect.top; });
      });
      if (safe.length) { transition(reactions.fly, 1, 1900); setDock(safe[Math.floor(Math.random() * safe.length)]); }
    }, interval);
    return () => { if (roamTimer.current) clearTimeout(roamTimer.current); };
  }, [pathname, motionReduced, paused, transition]);

  if (!visible) return null;

  const dockStyle = { "--viora-x": `${dock.left}px`, ...(dock.top ? { "--viora-y": `${dock.top}px` } : {}) } as CSSProperties;
  const reactToTap = (event: ReactPointerEvent<HTMLDivElement>) => {
    const now = performance.now();
    if (now - lastTap.current < 420) {
      transition({ index: 0, face: 11, label: "Wink" }, 3, 1800);
    } else {
      const bounds = event.currentTarget.getBoundingClientRect();
      const y = (event.clientY - bounds.top) / Math.max(1, bounds.height);
      const next = y < 0.32 ? reactions.welcome : y < 0.58 ? { index: 0, face: 10, label: "Proud" } : y < 0.8 ? reactions.celebrate : reactions.dance;
      transition(next, 3, 2400);
    }
    lastTap.current = now;
  };
  return <aside className="viora-dock is-roaming" style={dockStyle} aria-label="Viora robot companion">
    <div className="viora-stage" onPointerDown={reactToTap} onDoubleClick={(event) => event.preventDefault()}><Model state={state} reduced={motionReduced} paused={paused} /></div>
    <button className="viora-dismiss" type="button" aria-label={paused ? "Resume Viora" : "Pause Viora"} onClick={() => setPaused((value) => !value)}>{paused ? "▶" : "Ⅱ"}</button>
    <button className="viora-dismiss" type="button" aria-label="Hide Viora until the next page reload" onClick={() => setVisible(false)}>×</button>
</aside>;
}

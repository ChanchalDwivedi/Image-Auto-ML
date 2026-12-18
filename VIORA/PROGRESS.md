# VIORA • 15 December 2026

Independent prototype for Class Viola. Built from the six supplied sheets. No website dependency or runtime AI calls.

## Preview and reuse

Use Node 22. From a fresh extraction run npm ci, npm test, npm run build and npm start. Open localhost port 3000. Use the motion menu, speed buttons, face and accessory toggles, orbit controls and event presets. Narrow screens may need zooming out. Use app/controller.ts with catalog.json and the GLTFLoader result. Create one Viora per independent scene, call play(index, items) then update(deltaSeconds, faceIndex) every frame. Use preset(index) for the default face and props. The controller handles accessory visibility, expressions and blinking. Opening the raw exports without it shows all props together. Height is approximately 100 scene units.

## Editing

Open VIORA.blend in Blender 4.5.3. Select the VIORA armature and unmute one named NLA track. Use frames 1 through 73. Select Expression and edit Shape Keys. Basis is neutral. Reset other weights before testing a face. Kit_ objects start hidden in viewport and render. Enable the desired objects in the Outliner using catalog.json for names. Hand attachments descend from GripL and GripR. Components use rigid bone parenting. Save edits separately before regeneration. Running blender -b -P build.py from this folder replaces the generated master, exports and catalog. render.py produces a front inspection render from the open master.

## Progress and validation

- Modeled shell, face, jointed limbs, fingers and props. Inspected Blender front and side renders and corrected the initial reclining pose. check.png is the front inspection render.
- Added E01 through E12 from the chart and Blink. R01 through R20 follow the activity sheet. Inferred R21 through R27 for collecting, cleaning, download, repair, sitting and reclining.
- Tested Next production compilation and TypeScript. verify.mjs loads the binary in Three.js, samples bone transforms, runs the controller across all clips and checks prop visibility and facial weights. The test harness uses CommonJS for transpiled code and gives a Three.js deprecation warning. FBX reimport produced the original meshes, armature and action records. FBX playback equivalence remains unchecked. Blender reported an extension cache write denial during import.
- Open work includes closer helmet segmentation, eye and smile detailing, finger shapes, display lettering, topology cleanup at poles, and matching all accessory details. Lens is a ring, photo and chart are simplified, and the brush, pillow and wrench stand in for larger sets. Missing pieces include the vacuum, spray, blanket, detailed toolbox and secondary effects.
- Motions are procedural first passes. Props follow bones or keyed trajectories. Sorting lacks a release into trays, treadmill belt is static, and contact with keys, mug, ball and tools needs refinement. Foot sliding and clipping are possible. No IK contact solver or dedicated gesture library. Prop switches are immediate. Event mappings are local examples. Full browser visual QA, mobile performance, detailed 360 inspection, per-clip art review and production optimization remain open.

## Reactive preview

With Reactions on, sweep the pointer left and right twice over the stage. Double-tap for a wink. Head, hand, torso and leg hits use the bone hierarchy. W, X, C and D trigger wave, wink, cheer and dance. Escape clears a reaction. Temporary motion returns to the selected clip and accessories. The selected animation can restart on return.

Neutral idle with no props shows curiosity after 12 seconds, drowsiness at 30 and sleep at 35. Move, tap, scroll or press a key to wake. Nap sleeps until activity. To trigger an existing event from code in the same window while reactions are enabled, use window.dispatchEvent(new CustomEvent('viora:event', {detail:'Success'})). Use exact event names from app/controller.ts. No external connections.

Controller and reaction unit checks passed. Gesture tuning on physical touchscreens and browser visual testing remain open. The 3D exports have not changed in this revision.

## Current standalone release

Removed the overhead status overlay and retired R23 with its accessory. IDs R24 through R27 are unchanged. Resolve motion indices from clip names. The current model has 26 clips.

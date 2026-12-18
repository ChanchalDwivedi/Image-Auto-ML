import * as THREE from "three";
import type { GLTF } from "three/examples/jsm/loaders/GLTFLoader.js";
import catalog from "./catalog.json";

export const vioraClips = Object.keys(catalog.clips);
export const vioraEvents: Record<string, number> = {
  "Page opened": 2,
  "Search started": 5,
  "Upload received": 20,
  Processing: 3,
  "Results ready": 10,
  "Download ready": vioraClips.indexOf("R24_Download"),
  Success: 11,
  Error: 12,
  Inactive: 13,
};

export class VioraController {
  private mixer: THREE.AnimationMixer;
  private action?: THREE.AnimationAction;
  private morphMeshes: THREE.Mesh[] = [];
  private clipIndex = -1;

  constructor(private readonly gltf: GLTF) {
    this.mixer = new THREE.AnimationMixer(gltf.scene);
    gltf.scene.traverse((object) => {
      if ((object as THREE.Mesh).morphTargetInfluences?.length) this.morphMeshes.push(object as THREE.Mesh);
    });
  }

  play(index: number) {
    if (index < 0 || index >= vioraClips.length || this.clipIndex === index) return;
    this.action?.fadeOut(0.25);
    const clip = this.gltf.animations.find((item) => item.name === vioraClips[index]);
    if (!clip) return;
    this.action = this.mixer.clipAction(clip).reset().fadeIn(0.25).play();
    this.clipIndex = index;
    const accessoryNames = (catalog.clips as unknown as Record<string, [number, string[]]>)[vioraClips[index]]?.[1] ?? [];
    const props = catalog.props as Record<string, string[]>;
    const visibleNames = new Set(accessoryNames.flatMap((name) => props[name] ?? []));
    this.gltf.scene.traverse((object) => {
      if (object.name.startsWith("Kit_")) object.visible = visibleNames.has(object.name);
    });
  }

  update(delta: number, face: number, blink: boolean) {
    this.mixer.update(delta);
    for (const mesh of this.morphMeshes) {
      const influences = mesh.morphTargetInfluences;
      if (!influences) continue;
      influences.forEach((_, index) => {
        const target = index === face - 1 ? 1 : index === 11 && blink ? 1 : 0;
        influences[index] = THREE.MathUtils.damp(influences[index], target, 16, delta);
      });
    }
  }
}

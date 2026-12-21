import * as THREE from "three";
import type { GLTF } from "three/examples/jsm/loaders/GLTFLoader.js";
import catalog from "./catalog.json";

export const vioraClips = Object.keys(catalog.clips);
export const vioraFaces = catalog.faces;
export const vioraProps = Object.keys(catalog.props);
export const vioraEvents: Record<string, string> = {
  "Page opened": "R03_Welcome", "Search started": "R06_Search", "Upload received": "R21_Collect",
  "Image acquired": "R07_Photograph", "Image inspection": "R07_Photograph", "Image rejected": "R13_Concern", "Dataset cleaning": "R22_Clean",
  "Dataset sorting": "R08_Sort", Preprocessing: "R09_Type", "Training queued": "R26_Sit",
  Processing: "R10_Run", "Analysis started": "R11_Analyse", "Results ready": "R12_Celebrate",
  "Download ready": "R24_Download", Retrying: "R25_Repair", "Assistant processing": "R04_Think",
  "Assistant response": "R03_Welcome", "Notification arrived": "R02_Hover", Offline: "R13_Concern",
  "FAQ expanded": "R03_Welcome", "Prediction started": "R04_Think", "Prediction complete": "R11_Analyse",
  "Low confidence": "R13_Concern", "Project submitted": "R12_Celebrate", "Profile saved": "R03_Welcome",
  "Partial results": "R13_Concern",
  "Discovering Relevant Images": "R06_Search", "Downloading Images": "R07_Photograph",
  "Validating Image Quality": "R07_Photograph", "Removing Duplicates": "R22_Clean",
  "Balancing Dataset": "R08_Sort", "Preparing Dataset Splits": "R09_Type",
  "Dataset Preparation Completed": "R12_Celebrate", "Evaluation completed": "R11_Analyse",
  "Export ready": "R24_Download", "Project processing failed": "R13_Concern",
  "Project processing cancelled": "R13_Concern",
  "Requirements editing": "R04_Think", "Requirements clarified": "R12_Celebrate", "Architecture selected": "R12_Celebrate",
  "Model comparison": "R11_Analyse", "Report generating": "R09_Type", "Report ready": "R12_Celebrate",
  "Registration started": "R03_Welcome", "Registration success": "R12_Celebrate", "Login success": "R12_Celebrate",
  "Verification success": "R12_Celebrate", "Password reset": "R12_Celebrate", "Recovery requested": "R03_Welcome",
  "Login started": "R03_Welcome", "Password reset started": "R04_Think", "Verification requested": "R20_Rest",
  "Password strength": "R04_Think", "Training failed": "R13_Concern", "Cancelled": "R13_Concern",
  "Password entry": "R01_Idle", "Password entry complete": "R20_Rest", "Password visible": "R20_Rest",
  Online: "R03_Welcome", Error: "R13_Concern", Inactive: "R20_Rest", Success: "R12_Celebrate",
};

export function clipIndex(name: string): number {
  return vioraClips.indexOf(name);
}

export function clipAccessories(name: string): string[] {
  return (catalog.clips as unknown as Record<string, [number, string[]]>)[name]?.[1] ?? [];
}

export class VioraController {
  private mixer: THREE.AnimationMixer;
  private action?: THREE.AnimationAction;
  private morphMeshes: THREE.Mesh[] = [];
  private clipIndex = -1;
  private paused = false;
  private head = this.gltf.scene.getObjectByName("Head");
  private headOffset = { x: 0, z: 0 };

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
    const accessoryNames = clipAccessories(vioraClips[index]);
    const props = catalog.props as Record<string, string[]>;
    const visibleNames = new Set(accessoryNames.flatMap((name) => props[name] ?? []));
    this.gltf.scene.traverse((object) => {
      if (object.name.startsWith("Kit_")) object.visible = visibleNames.has(object.name);
    });
  }

  update(delta: number, face: number, blink: boolean, eyesClosed = false) {
    if (!this.paused) this.mixer.update(delta);
    for (const mesh of this.morphMeshes) {
      const influences = mesh.morphTargetInfluences;
      if (!influences) continue;
      influences.forEach((_, index) => {
        const target = index === face - 1 ? 1 : index === 11 && (blink || eyesClosed) ? 1 : 0;
        influences[index] = THREE.MathUtils.damp(influences[index], target, 16, delta);
      });
    }
  }

  setPaused(paused: boolean, reduced: boolean) {
    this.paused = paused;
    this.mixer.timeScale = paused ? 0 : reduced ? 0.55 : 1;
  }

  followPointer(x: number, y: number, delta: number) {
    if (!this.head) return;
    this.head.rotation.x -= this.headOffset.x;
    this.head.rotation.z -= this.headOffset.z;
    const factor = 1 - Math.exp(-5 * Math.min(delta, 0.05));
    this.headOffset.x += (-y * 0.08 - this.headOffset.x) * factor;
    this.headOffset.z += (x * 0.14 - this.headOffset.z) * factor;
    this.head.rotation.x += this.headOffset.x;
    this.head.rotation.z += this.headOffset.z;
  }
}

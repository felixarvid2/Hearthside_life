// Character creator preview: a soft studio backdrop, three-point lighting and a CharacterView of the shown
// draft. Views (front / side / back / face) ease the camera; rotate turns the person, zoom moves closer.
// The person is framed inside the uncovered canvas area reported through setInsets.

import * as THREE from 'three';
import type { AnimId } from '../core/anim';
import type { CharacterAssets } from '../characters/assets';
import { STAGE_HEIGHTS } from '../characters/assets';
import type { PersonView } from '../characters/personView';
import { createPersonView, wantsModular } from '../characters/personView';
import { ModularCharacterView } from '../characters/modular/ModularCharacterView';
import { outfitFor } from '../characters/outfits';
import type { ContentDB } from '../content/types';
import type { PersonDraft } from '../core/drafts';
import type { CreatorPreviewOptions } from '../game/api';
import type { Insets } from './cameraRig';

type View = 'front' | 'side' | 'back' | 'face';

const ease = (t: number) => 1 - Math.pow(1 - t, 3);

function backdropTexture(): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = 16; c.height = 256;
  const ctx = c.getContext('2d')!;
  const g = ctx.createLinearGradient(0, 0, 0, 256);
  g.addColorStop(0, '#f6ede0');
  g.addColorStop(0.6, '#efe2cf');
  g.addColorStop(1, '#e6d4bd');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 16, 256);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

export class CreatorScene {
  readonly scene = new THREE.Scene();
  readonly camera = new THREE.PerspectiveCamera(28, 1, 0.1, 60);
  private view: PersonView | null = null;
  private last: { person: PersonDraft; opts: CreatorPreviewOptions } | null = null;
  private frameKey = '';
  private appearanceKey = '';
  private outfitKey = '';
  private anim: AnimId = 'idle';
  /** Height of the shown person's life stage relative to an adult: the camera frames a child closer (a baby sits up in the preview). */
  private stageK = 1;
  private yaw = 0;
  private targetYaw = 0;
  private zoomF = 1;
  /** Head height of the shown modular body (cached per body id): the face close-up is anchored to it. */
  private headY: { key: string; y: number } | null = null;
  private viewName: View = 'front';
  /** Camera state eased between views: look-at height, distance factor. */
  private cam = { y: 0.95, h: 1.95, ty: 0.95, th: 1.95, t: 1 };
  private insets: Insets = { left: 0, right: 0, top: 0, bottom: 0 };
  private width = 1;
  private height = 1;
  reducedMotion = false;
  private readonly bgTex = backdropTexture();

  constructor(private readonly assets: CharacterAssets, private readonly content: ContentDB) {
    const s = this.scene;
    s.background = new THREE.Color('#efe4d4');
    // curved backdrop
    const back = new THREE.Mesh(
      new THREE.CylinderGeometry(9, 9, 12, 48, 1, true, -Math.PI * 0.75, Math.PI * 1.5),
      new THREE.MeshBasicMaterial({ map: this.bgTex, side: THREE.BackSide }),
    );
    back.position.set(0, 5.6, 0);
    back.rotation.y = Math.PI;
    s.add(back);
    const floor = new THREE.Mesh(new THREE.CircleGeometry(9, 48).rotateX(-Math.PI / 2), new THREE.MeshStandardMaterial({ color: '#e8d9c3', roughness: 0.95 }));
    floor.receiveShadow = true;
    s.add(floor);
    const disc = new THREE.Mesh(new THREE.CylinderGeometry(0.75, 0.8, 0.06, 48), new THREE.MeshStandardMaterial({ color: '#f7efe3', roughness: 0.7 }));
    disc.position.y = 0.03;
    disc.receiveShadow = true;
    s.add(disc);
    // three-point lighting
    s.add(new THREE.HemisphereLight('#fff6ea', '#b49a7c', 1.15));
    const key = new THREE.DirectionalLight('#fff1dc', 2.4);
    key.position.set(2.5, 3.2, 4);
    key.castShadow = true;
    key.shadow.mapSize.set(1024, 1024);
    const sc = key.shadow.camera; sc.left = -1.5; sc.right = 1.5; sc.top = 2.4; sc.bottom = -0.4; sc.near = 0.5; sc.far = 12;
    key.shadow.bias = -0.0006;
    s.add(key);
    const fill = new THREE.DirectionalLight('#dfe8ff', 0.7);
    fill.position.set(-3, 0.5, 3);
    s.add(fill);
    const rim = new THREE.DirectionalLight('#ffe2c0', 1.4);
    rim.position.set(-1, 3, -4);
    s.add(rim);
  }

  setSize(w: number, h: number): void { this.width = w; this.height = h; }
  setInsets(i: Insets): void { this.insets = { ...i }; }

  show(person: PersonDraft, opts: CreatorPreviewOptions): void {
    this.last = { person, opts };
    const outfit = outfitFor(person, opts.category);
    const stage = person.lifeStage ?? 'adult';
    const ak = `${stage}|${JSON.stringify(person.appearance)}`;
    const ok = `${opts.category}|${JSON.stringify(outfit)}`;
    // the implementation can change with the life stage (modular adults, classic children)
    if (this.view && wantsModular(this.assets, stage) !== this.view.modular) this.hide();
    if (!this.view) {
      this.view = createPersonView(this.assets, this.content, person.appearance, outfit, stage, opts.category);
      this.view.setBabyUpright(true);
      this.view.root.traverse((o) => { o.castShadow = true; o.frustumCulled = false; });
      this.scene.add(this.view.root);
      this.appearanceKey = ak;
      this.outfitKey = ok;
      this.frameKey = person.appearance.frame;
    } else {
      if (ak !== this.appearanceKey) { this.view.setAppearance(person.appearance, stage); this.view.setBabyUpright(true); this.appearanceKey = ak; }
      if (ok !== this.outfitKey) { this.view.setOutfit(outfit, opts.category); this.outfitKey = ok; }
      if (person.appearance.frame !== this.frameKey) { this.frameKey = person.appearance.frame; this.view.root.traverse((o) => { o.castShadow = true; o.frustumCulled = false; }); }
    }
    const k = (stage === 'baby' ? 0.5 : STAGE_HEIGHTS[stage]) / STAGE_HEIGHTS.adult;
    if (k !== this.stageK) { this.stageK = k; this.setView(this.viewName); }
    if (opts.anim !== this.anim || !this.view) {
      this.anim = opts.anim;
      this.view.play(opts.anim, { fade: 0.25, posture: 'standing' });
    }
  }

  /** Drops the preview person (leaving the creator). */
  hide(): void {
    this.view?.dispose();
    this.view = null;
    this.headY = null;
    this.appearanceKey = this.outfitKey = '';
    this.anim = 'idle';
  }

  get active(): boolean { return this.view !== null; }

  /** Rebuilds the shown person on the assets' current character style. */
  refreshStyle(): void {
    if (this.view && wantsModular(this.assets, this.view.lifeStage) !== this.view.modular && this.last) {
      const { person, opts } = this.last;
      this.hide();
      this.show(person, opts);
      return;
    }
    this.view?.refreshStyle();
    this.view?.root.traverse((o) => { o.castShadow = true; o.frustumCulled = false; });
  }

  setView(v: View): void {
    this.viewName = v;
    const yaw = v === 'side' ? Math.PI / 2 : v === 'back' ? Math.PI : 0;
    // keep turning the short way from the current yaw
    const k = Math.round((this.targetYaw - yaw) / (Math.PI * 2));
    this.targetYaw = yaw + k * Math.PI * 2;
    const lift = this.view?.modular && this.view.lifeStage !== 'baby' ? 0.034 : 0;
    this.cam.ty = (v === 'face' ? 1.56 : 0.95 + lift) * this.stageK;
    this.cam.th = (v === 'face' ? 0.8 : 1.95) * this.stageK;
    this.cam.t = this.reducedMotion ? 1 : 0;
    if (this.reducedMotion) { this.yaw = this.targetYaw; this.cam.y = this.cam.ty; this.cam.h = this.cam.th; }
    this.zoomF = 1;
  }

  /**
   * Modular bodies are a little taller than the classic adult the face close-up was tuned for: anchor it to the Head joint
   * (classic: 1.56 m for a Head at 1.585 m) on the face's centre. creator/framing.ts frameShot is
   * not used here: it frames the whole viewport, while this camera frames the part the editing panel leaves free.
   */
  private anchorFace(v: PersonView): void {
    if (!(v instanceof ModularCharacterView) || v.busy || this.viewName !== 'face') return;
    const key = `${v.character.bodyId}|${v.lifeStage}`;
    if (this.headY?.key !== key) {
      const head = v.bone('Head');
      if (!head) return;
      v.root.updateWorldMatrix(true, true);
      this.headY = { key, y: head.getWorldPosition(new THREE.Vector3()).y - v.root.position.y };
    }
    // Scale the crop with the head itself. Young children's heads are a much
    // larger share of their height, and a seated baby is shorter still.
    const headSize = v.root.scale.y * v.character.headScale;
    const ty = this.headY.y + v.root.position.y + 0.105 * headSize;
    const th = 0.62 * headSize;
    if (Math.abs(ty - this.cam.ty) < 1e-4 && Math.abs(th - this.cam.th) < 1e-4) return;
    this.cam.ty = ty;
    this.cam.th = th;
    if (this.cam.t >= 1) { this.cam.y = ty; this.cam.h = th; }
  }

  rotate(d: number): void {
    if (!Number.isFinite(d)) return;
    this.targetYaw += d;
    if (this.reducedMotion) this.yaw = this.targetYaw;
  }

  zoom(f: number): void {
    if (!Number.isFinite(f) || f <= 0) return;
    this.zoomF = Math.max(0.35, Math.min(2.2, this.zoomF / f));
  }

  update(dt: number): void {
    const v = this.view;
    if (!v) return;
    v.update(dt);

    this.yaw += (this.targetYaw - this.yaw) * Math.min(1, dt * 8);
    v.root.rotation.y = this.yaw;
    // The UBC idle clip sinks the soles about 3.6 cm below the rig origin
    // at adult scale. Keep shoes visible above the preview platform.
    const soles = v.modular && v.lifeStage !== 'baby' ? 0.036 * v.root.scale.y : 0;
    v.root.position.set(0, 0.06 + soles - v.floorDrop, 0);
    this.anchorFace(v);
    if (this.cam.t < 1) {
      const t0 = this.cam.t;
      this.cam.t = Math.min(1, t0 + dt / 0.5);
      const e0 = ease(t0), e1 = ease(this.cam.t);
      const k = e0 >= 1 ? 1 : (e1 - e0) / (1 - e0);
      this.cam.y += (this.cam.ty - this.cam.y) * k;
      this.cam.h += (this.cam.th - this.cam.h) * k;
    }
    // frame the visible height `h * zoom` (metres) inside the uncovered area
    const W = this.width, H = this.height, i = this.insets;
    const vw = Math.max(40, W - i.left - i.right), vh = Math.max(40, H - i.top - i.bottom);
    const cam = this.camera;
    cam.aspect = W / H;
    const fovRad = cam.fov * Math.PI / 180;
    const span = this.cam.h * this.zoomF;
    // the visible area's height in canvas fraction; fit horizontally on narrow areas
    const fitH = span / (vh / H);
    const fitW = (span * 0.62) / (vw / W) / cam.aspect;
    const fullH = Math.max(fitH, fitW);
    const dist = fullH / (2 * Math.tan(fovRad / 2));
    cam.position.set(0, this.cam.y + Math.min(0.12, span * 0.06), dist);
    cam.lookAt(0, this.cam.y, 0);
    const cx = (i.left + (W - i.right)) / 2, cy = (i.top + (H - i.bottom)) / 2;
    cam.setViewOffset(W, H, W / 2 - cx, H / 2 - cy, W, H);
    cam.updateProjectionMatrix();
  }

  get viewMode(): View { return this.viewName; }

  dispose(): void {
    this.hide();
    this.bgTex.dispose();
    this.scene.traverse((o) => { const m = o as THREE.Mesh; if (m.isMesh) { m.geometry.dispose(); (m.material as THREE.Material).dispose(); } });
  }
}

export const LOADING_ANIMS = [
  "cube",
  "press",
  "rings",
  "tetromino",
  "shapes",
  "cat",
  "skate",
] as const;

export type LoadingAnim = (typeof LOADING_ANIMS)[number];

export const LOADING_MESSAGES = [
  "Estamos armando tres respuestas.",
  "Comparando las opciones a ciegas.",
  "Preparando las tres versiones.",
  "Un momento, casi listo.",
];

let nextAnim = 0;

export function pickLoadingAnim(): LoadingAnim {
  const anim = LOADING_ANIMS[nextAnim % LOADING_ANIMS.length];
  nextAnim += 1;
  return anim;
}

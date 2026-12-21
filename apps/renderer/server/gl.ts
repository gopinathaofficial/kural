import type { OpenGlRenderer } from "@remotion/renderer";

/** WebGL backend for Remotion. swangle (software) is the safe default in the GPU-less container. */
export function glMode(): OpenGlRenderer {
  const v = process.env.REMOTION_GL;
  const allowed = ["swangle", "angle", "angle-egl", "vulkan", "egl", "swiftshader"];
  return (allowed.includes(v ?? "") ? v : "swangle") as OpenGlRenderer;
}

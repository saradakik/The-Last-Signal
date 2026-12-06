/* Shared colours for the canvas renderers (mirrors the CSS variables in style.css). */
const PAL = {
  bg: "#07090c", bg2: "#0c0f13", panel: "#11151a", line: "#252c35", line2: "#343e4a",
  text: "#d7dce2", dim: "#8b95a1", faint: "#566170",
  amber: "#f2a93b", steel: "#7488a0", mint: "#3fe0b5", lime: "#c6f24b", red: "#ff4d3d", white: "#ffffff",
};
function rgba(hex, a) {
  const n = parseInt(hex.slice(1), 16);
  return `rgba(${n >> 16 & 255},${n >> 8 & 255},${n & 255},${a})`;
}

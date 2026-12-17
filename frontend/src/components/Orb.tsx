/**
 * The Pearl orb. For now it's made with CSS (see globals.css).
 * Later we'll replace it with a real 3D orb (React Three Fiber),
 * and the rest of the app won't need to change: that's why it's its own component.
 */

type OrbProps = {
  size?: number;
  thinking?: boolean; // true = the orb swirls faster while Pearl is working
};

export default function Orb({ size = 92, thinking = false }: OrbProps) {
  return (
    <div
      aria-hidden="true"
      className={`orb ${thinking ? "orb--thinking" : ""}`}
      style={{ width: size, height: size }}
    />
  );
}

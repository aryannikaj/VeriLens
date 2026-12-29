import { useLayoutEffect, useRef } from "react";
import { playEntrance } from "./processorEntrance";

export function Processor({ animate = false }: { animate?: boolean }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  useLayoutEffect(() => {
    if (canvas.current) return playEntrance(canvas.current);
  }, [animate]);

  return (
    <div
      className="processor"
      aria-hidden="true"
      onPointerMove={(event) => {
        if (event.pointerType !== "mouse") return;
        const el = event.currentTarget;
        const rect = el.getBoundingClientRect();
        el.style.setProperty(
          "--shine-x",
          ((event.clientX - rect.left) / rect.width) * 100 + "%",
        );
        el.style.setProperty(
          "--shine-y",
          ((event.clientY - rect.top) / rect.height) * 100 + "%",
        );
      }}
    >
      {animate && <canvas ref={canvas} />}
    </div>
  );
}

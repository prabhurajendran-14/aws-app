import type { RefObject } from 'react'

/** Dims the page around the parts. It takes no clicks, so everything below it still works. */
export function Spotlight({ lit, drawing, target }: { lit: boolean; drawing: RefObject<SVGSVGElement | null>; target: string }) {
  return (
    <svg
      ref={drawing} aria-hidden="true" data-tour-spotlight data-lit={lit ? target : undefined}
      className={`pointer-events-none fixed inset-0 z-10 size-full transition-opacity duration-250 motion-reduce:transition-none print:hidden ${lit ? '' : 'opacity-0'}`}
    >
      <mask id="tour-spotlight">
        <rect width="100%" height="100%" fill="white" />
        <path fill="black" />
      </mask>
      <rect width="100%" height="100%" mask="url(#tour-spotlight)" className="fill-ink/45" />
      {/* The white edge keeps the ring clear on the dark header of the Download page. */}
      <path fill="none" strokeWidth="7" className="stroke-white" />
      <path data-ring fill="none" strokeWidth="3" className="stroke-primary" />
    </svg>
  )
}


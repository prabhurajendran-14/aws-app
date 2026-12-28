import type { ReactNode } from 'react'
import type { Deletion } from '../types/api'
import { DeleteDocument } from './DeleteDocument'

type Props = { runId: string; words: ReactNode; onDeleted: (state: Deletion['state']) => void; children?: ReactNode }

/** The strip at the bottom of a document's pages. On a wide screen it stays in view. */
export function DocumentBar({ runId, words, onDeleted, children }: Props) {
  return (
    <footer
      aria-label="This document"
      className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 border-t border-divider bg-white px-[clamp(14px,2.5vw,30px)] py-2.5 min-[1030px]:sticky min-[1030px]:bottom-0 min-[1030px]:z-2 print:hidden"
    >
      <p className="text-[15px] text-ink-soft">{words}</p>
      <div className="flex flex-wrap items-center gap-2.5">
        {children}
        <DeleteDocument runId={runId} onDeleted={onDeleted} />
      </div>
    </footer>
  )
}

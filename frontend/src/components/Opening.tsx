import type { ReactNode } from 'react'
import { HelpLink } from './HelpLink'
import { HomeButton } from './HomeLink'
import { Message } from './Message'

type Props = {
  page: string
  waiting: string
  note?: string // more about the waiting
  problem: string
  children?: ReactNode // what the user can do about the problem
}

/** What a page shows until its document is there, or when it cannot be opened. */
export function Opening({ page, waiting, note, problem, children }: Props) {
  return (
    <>
      <title>{`${page} - AI Document QA`}</title>
      <header className="flex flex-wrap items-center justify-between gap-x-8 bg-primary px-[clamp(20px,2.5vw,32px)] py-4.5 text-white">
        <HomeButton />
        <HelpLink />
      </header>
      <main className="px-[clamp(20px,5vw,72px)] py-10">
        {/* Always there, because a screen reader only reads out what is added to it. */}
        <div role="status">
          {!problem && <p>{waiting}</p>}
          {!problem && note && <p className="mt-2 max-w-[34em] text-ink-soft">{note}</p>}
        </div>
        {problem && <Message>{problem}</Message>}
        {problem && children && <div className="mt-5">{children}</div>}
      </main>
    </>
  )
}

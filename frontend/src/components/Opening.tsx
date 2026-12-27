import type { ReactNode } from 'react'
import { HelpLink } from './HelpLink'
import { HomeButton } from './HomeLink'
import { Message } from './Message'

type Props = {
  page: string
  waiting: string
  silent?: boolean // the server has not answered for a while
  problem: string
  action?: ReactNode // what the user can do about the problem
  children?: ReactNode // in place of the sentence, when there is more to say about the waiting
}

/**
 * What a page shows until its document is there, or when it cannot be opened: one card.
 *
 * The two lines that a screen reader reads out by itself are always there, because it only notices what is
 * added to them.
 */
export function Opening({ page, waiting, silent = false, problem, action, children }: Props) {
  return (
    <div className="flex min-h-screen flex-col">
      <title>{`${page} - AI Document QA`}</title>
      <header className="flex flex-wrap items-center justify-between gap-x-8 bg-primary px-[clamp(20px,2.5vw,32px)] py-4.5 text-white">
        <HomeButton />
        <HelpLink />
      </header>
      <main className="flex flex-1 flex-col items-center bg-desk px-[clamp(14px,3vw,48px)] py-[clamp(28px,10vh,96px)]">
        <div data-card className="w-full max-w-[600px] rounded-lg bg-white px-[clamp(20px,5vw,40px)] py-9 shadow-sm">
          <p role="status">{!problem && !children && waiting}</p>
          {!problem && children}
          <p aria-live="polite" className="font-medium not-empty:mt-5">
            {!problem && silent && 'Trying to reach the server again…'}
          </p>
          {problem && <Message>{problem}</Message>}
          {problem && action && <div className="mt-5">{action}</div>}
        </div>
      </main>
    </div>
  )
}

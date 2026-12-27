import { HelpLink } from './HelpLink'
import { HomeButton } from './HomeLink'
import { Message } from './Message'

type Props = { page: string; waiting: string; problem: string }

/** What a page shows until its document is there, or when it cannot be opened. */
export function Opening({ page, waiting, problem }: Props) {
  return (
    <>
      <title>{`${page} - AI Document QA`}</title>
      <header className="flex flex-wrap items-center justify-between gap-x-8 bg-primary px-[clamp(20px,2.5vw,32px)] py-4.5 text-white">
        <HomeButton />
        <HelpLink />
      </header>
      <main className="px-[clamp(20px,5vw,72px)] py-10">
        {problem ? <Message>{problem}</Message> : <p role="status">{waiting}</p>}
      </main>
    </>
  )
}

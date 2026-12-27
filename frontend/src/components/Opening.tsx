import { UPLOAD_ADDRESS } from '../lib/address'
import { HelpLink } from './HelpLink'
import { Message } from './Message'

type Props = { page: string; waiting: string; problem: string }

/** What a page shows until its document is there, or when it cannot be opened. */
export function Opening({ page, waiting, problem }: Props) {
  return (
    <main className="flex flex-col items-start gap-5 px-[clamp(20px,5vw,72px)] py-10">
      <title>{`${page} - AI Document QA`}</title>
      {problem ? (
        <>
          <Message>{problem}</Message>
          <a href={UPLOAD_ADDRESS} className="text-primary underline hover:text-primary-hover">Check another document</a>
        </>
      ) : (
        <p role="status">{waiting}</p>
      )}
      <HelpLink className="text-primary hover:text-primary-hover" />
    </main>
  )
}

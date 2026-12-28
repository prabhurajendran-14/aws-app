import type { ReactNode, Ref } from 'react'
import { HelpLink } from './HelpLink'
import { HomeButton } from './HomeLink'

/** The rounded check mark of the app. */
function Mark() {
  return (
    <svg aria-hidden="true" viewBox="0 0 32 32" className="size-9 flex-none">
      <defs>
        <linearGradient id="brand-mark" x1="0" y1="0" x2="1" y2="1">
          <stop stopColor="var(--color-mark-from)" />
          <stop offset="1" stopColor="var(--color-mark-to)" />
        </linearGradient>
      </defs>
      <rect width="32" height="32" rx="9" fill="url(#brand-mark)" />
      <path
        d="M9.5 16.5l4.5 4.5 9-10" className="fill-none stroke-primary-hover" strokeWidth="3.2" strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  )
}

type HeaderProps = {
  home?: boolean // whether there is a Home button: on every page but Home itself
  help?: boolean
  start?: ReactNode // beside the name of the app
  children?: ReactNode // at the right
}

/** The dark bar at the top of every page. */
export function AppHeader({ home = true, help = true, start, children }: HeaderProps) {
  return (
    <header className="bar flex flex-wrap items-center gap-x-3 gap-y-2 border-b border-night-edge bg-night px-[clamp(14px,2.5vw,30px)] py-2.5 print:hidden">
      {home && <HomeButton />}
      <div className="flex items-center gap-2.5">
        <Mark />
        <p className={`text-[17px] font-bold tracking-tight ${home ? 'max-[480px]:sr-only' : ''}`}>AI Document QA</p>
      </div>
      {start}
      <div className="ml-auto flex flex-wrap items-center gap-x-4 gap-y-2">
        {help && <HelpLink />}
        {children}
      </div>
    </header>
  )
}

type BannerProps = {
  title: string
  titleRef?: Ref<HTMLHeadingElement>
  about?: string // the ID of the text that is read out with the title
  file?: string // the name of the document
  prints?: boolean // as plain text, for a page that is printed
  low?: boolean // where the page below needs the height
  children?: ReactNode
}

/** The dark band with the title of the page. */
export function Banner({ title, titleRef, about, file, prints = false, low = false, children }: BannerProps) {
  return (
    <div className={`night px-[clamp(16px,3.5vw,44px)] ${prints ? 'print:bg-none print:p-0 print:text-ink' : 'print:hidden'} ${low ? 'py-3' : 'py-[clamp(18px,3vw,30px)]'}`}>
      {file && <p className="text-sm font-semibold wrap-anywhere text-night-mint print:text-ink">{file}</p>}
      <h1
        ref={titleRef} tabIndex={-1} aria-describedby={about}
        className={`mt-0.5 font-bold tracking-tight wrap-anywhere outline-none print:text-[18pt] ${low ? 'text-2xl/tight' : 'text-[clamp(27px,4vw,40px)]/[1.12]'}`}
      >
        {title}
      </h1>
      {children}
    </div>
  )
}

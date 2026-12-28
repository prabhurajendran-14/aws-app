import { useContext, type ComponentProps } from 'react'
import { UPLOAD_ADDRESS } from '../lib/address'
import { Home } from '../lib/home'
import { Button } from './ui/button'

/** Goes to the Upload page, and ends the tour. */
export function HomeLink(props: ComponentProps<'a'>) {
  const { goHome } = useContext(Home)
  return (
    <a
      href={UPLOAD_ADDRESS} {...props}
      onClick={(event) => {
        if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return // a new tab, for the browser
        event.preventDefault()
        goHome()
      }}
    />
  )
}

/** The way home, at the top left of every page. During the tour it stays in the same corner while the page
 * scrolls, above the dimmed page. BELOW_HOME in lib/spotlight.ts keeps the card and the parts away from it. */
export function HomeButton() {
  const { touring } = useContext(Home)
  return (
    <div className="size-11 flex-none print:hidden">
      <Button
        asChild variant="outline"
        // Two rings, because during the tour it can be on the dark bar and on the pale page.
        className={`size-11 px-0 text-primary focus-visible:ring-2 focus-visible:ring-white focus-visible:outline-ink ${touring ? 'fixed top-2.5 left-[clamp(14px,2.5vw,30px)] z-20' : ''}`}
      >
        <HomeLink aria-label="Home" title="Home">
          <svg
            aria-hidden="true" viewBox="0 0 20 20" className="size-5.5 flex-none fill-none stroke-current"
            strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round"
          >
            <path d="M2.5 9.5 10 3l7.5 6.5M4.75 8v9h10.5V8M8.25 17v-4.75h3.5V17" />
          </svg>
        </HomeLink>
      </Button>
    </div>
  )
}

import { useEffect, useEffectEvent } from 'react'
import { HomeLink } from './HomeLink'

/** Shown after the tour was closed early, until the next click on the page. atHome: on the Upload page. */
export function TourClosed({ atHome, onGone }: { atHome: boolean; onGone: () => void }) {
  const gone = useEffectEvent(onGone)
  useEffect(() => {
    // On the way down, so that the click that closed the tour does not count. After the click has done
    // its work, or the link in the message would be gone before it is followed.
    const clicked = () => { setTimeout(() => gone()) }
    document.addEventListener('click', clicked, true)
    return () => document.removeEventListener('click', clicked, true)
  }, [])
  return (
    <p
      data-tour-closed
      className="fixed inset-x-3 top-20 z-20 mx-auto w-fit rounded-lg bg-white px-4 py-2 shadow-xl ring-2 ring-primary print:hidden"
    >
      {atHome ? 'Tour closed.' : (
        <>
          Tour closed. Carry on here, or go to{' '}
          <HomeLink className="inline-flex min-h-11 items-center font-medium text-primary underline hover:text-primary-hover">Home</HomeLink>.
        </>
      )}
    </p>
  )
}

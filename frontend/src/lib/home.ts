import { createContext } from 'react'
import { UPLOAD_ADDRESS } from './address'

/** For the Home button, which is on every page. The app replaces both during a tour. */
export const Home = createContext({
  touring: false, // the card of the tour is on this page
  goHome: () => { window.location.hash = UPLOAD_ADDRESS },
})

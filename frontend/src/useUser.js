import { createContext, useContext } from 'react'

// Lets any component read who is logged in, without passing it down by hand.
export const UserContext = createContext(null)

export function useUser() {
  return useContext(UserContext)
}

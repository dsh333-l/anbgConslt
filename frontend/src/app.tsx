import { PropsWithChildren } from 'react'
import './app.css'

function App({ children }: PropsWithChildren<unknown>) {
  return children as JSX.Element
}

export default App

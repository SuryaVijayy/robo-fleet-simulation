import Decision from './Decision'
import Lab from './Lab'
import Editor from './physical/Editor'
import Operations from './operations/Operations'
import { createRoot } from 'react-dom/client'
import App from './App'
import Fleet from './fleet/Fleet'
import './style.css'
import './fleet/fleet.css'

createRoot(document.getElementById('root')!).render(
  new URLSearchParams(location.search).get('mode') === 'optimize' ? (
    <Decision />
  ) : new URLSearchParams(location.search).get('mode') === 'experiments' ? (
    <Lab />
  ) : new URLSearchParams(location.search).get('mode') === 'single' ? (
    <App />
  ) : new URLSearchParams(location.search).get('mode') === 'operations' ? (
    <Operations />
  ) : new URLSearchParams(location.search).get('mode') === 'physical' ? (
    <Editor />
  ) : (
    <Fleet />
  ),
)

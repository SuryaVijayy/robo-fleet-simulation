import Decision from './Decision'
import Lab from './Lab'
import Editor from './physical/Editor'
import Operations from './operations/Operations'
import { createRoot } from 'react-dom/client'
import App from './App'
import Fleet from './fleet/Fleet'
import './style.css'
import './fleet/fleet.css'

import Overview from './Overview'
import './workspace.css'
const pages = [
  ['overview', 'Overview', Overview],
  ['physical', 'Physical', Editor],
  ['experiments', 'Experiments', Lab],
  ['optimize', 'Optimize', Decision],
  ['operations', 'Operations', Operations],
  ['fleet', 'Grid fleet', Fleet],
  ['single', 'Single robot', App],
] as const
const mode = new URLSearchParams(location.search).get('mode')
const [active, , Page] = pages.find(([k]) => k === mode) ?? pages[0]
createRoot(document.getElementById('root')!).render(
  <>
    <header>
      <nav aria-label="Workspace" className="workspace">
        <strong>RoboFleet</strong>
        {pages.map(([k, label]) => (
          <a
            key={k}
            href={'?mode=' + k}
            aria-current={active === k ? 'page' : undefined}
          >
            {label}
          </a>
        ))}
      </nav>
    </header>
    <Page />
  </>,
)

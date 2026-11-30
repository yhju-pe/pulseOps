import { useEffect, useRef, useState } from 'react'
import { announce, type Observed } from '../../../shared/announce'
import { deriveView } from '../../../shared/view'
import { useStore } from '../store'

const observe = (): Observed => {
  const { app, now } = useStore.getState()
  const targets: Observed['targets'] = {}
  for (const target of app.targets) {
    const view = deriveView(
      target,
      app.runtime[target.id],
      app.comm.state,
      app.backend.ioc === 'ready',
      now
    )
    targets[target.id] = { name: target.name, display: view.display }
  }
  return { comm: app.comm.state, targets }
}

/** Live regions for screen readers. Outages use role="alert". */
export const Announcer = () => {
  // The sequence number replaces the node, so the same text is announced again.
  const [urgent, setUrgent] = useState({ text: '', sequence: 0 })
  const [polite, setPolite] = useState({ text: '', sequence: 0 })
  const previous = useRef<Observed | null>(null)

  useEffect(() => {
    previous.current = observe()
    return useStore.subscribe(() => {
      const next = observe()
      if (previous.current) {
        const messages = announce(previous.current, next)
        if (messages.urgent.length > 0) {
          const text = messages.urgent.join(' ')
          setUrgent((last) => ({ text, sequence: last.sequence + 1 }))
        }
        if (messages.polite.length > 0) {
          const text = messages.polite.join(' ')
          setPolite((last) => ({ text, sequence: last.sequence + 1 }))
        }
      }
      previous.current = next
    })
  }, [])

  return (
    <div className="sr-only">
      <p role="alert" data-announcer="urgent">
        <span key={urgent.sequence} data-sequence={urgent.sequence}>
          {urgent.text}
        </span>
      </p>
      <p role="status" data-announcer="polite">
        <span key={polite.sequence}>{polite.text}</span>
      </p>
    </div>
  )
}

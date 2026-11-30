import { useState } from 'react'
import { Announcer } from './components/Announcer'
import { ConnectionBanner, Header } from './components/Header'
import { IncidentHistory } from './components/IncidentHistory'
import { RemoveDialog, TargetFormDialog } from './components/TargetDialogs'
import { TargetDetail } from './components/TargetDetail'
import { TargetTable } from './components/TargetTable'
import { useStore } from './store'

type Editing = { type: 'none' } | { type: 'add' } | { type: 'edit' | 'remove'; id: string }

export const App = () => {
  const targets = useStore((store) => store.app.targets)
  const selectedId = useStore((store) => store.selectedId)
  const select = useStore((store) => store.select)
  const [editing, setEditing] = useState<Editing>({ type: 'none' })

  // Derived during render: no effect needed to keep a valid selection.
  const selected = targets.find((target) => target.id === selectedId) || targets[0]
  const subject =
    editing.type === 'edit' || editing.type === 'remove'
      ? targets.find((target) => target.id === editing.id)
      : undefined
  const close = () => setEditing({ type: 'none' })
  const saved = (targetId: string) => {
    select(targetId)
    close()
  }

  return (
    <div className="flex h-full flex-col">
      <Header onAdd={() => setEditing({ type: 'add' })} />
      <ConnectionBanner />
      <main className="grid min-h-0 flex-1 grid-cols-[minmax(0,1fr)_minmax(360px,440px)] grid-rows-[minmax(0,1fr)_minmax(140px,32%)]">
        <div className="min-h-0 overflow-auto">
          <TargetTable selectedId={selected ? selected.id : ''} />
        </div>
        <aside className="row-span-2 min-h-0 overflow-auto border-l border-line bg-surface">
          {selected ? (
            <TargetDetail
              key={selected.id}
              target={selected}
              onEdit={() => setEditing({ type: 'edit', id: selected.id })}
              onRemove={() => setEditing({ type: 'remove', id: selected.id })}
            />
          ) : (
            <p className="p-4 text-muted">선택한 대상이 없습니다.</p>
          )}
        </aside>
        <div className="flex min-h-0 flex-col border-t border-line">
          <IncidentHistory />
        </div>
      </main>
      <Announcer />
      {editing.type === 'add' ? (
        <TargetFormDialog target={null} onClose={close} onSaved={saved} />
      ) : null}
      {editing.type === 'edit' && subject ? (
        <TargetFormDialog target={subject} onClose={close} onSaved={saved} />
      ) : null}
      {editing.type === 'remove' && subject ? (
        <RemoveDialog target={subject} onClose={close} />
      ) : null}
    </div>
  )
}

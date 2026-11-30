import { useState, type FormEvent } from 'react'
import type { TargetConfig, TargetKind } from '../../../shared/types'
import { parseTargetInput } from '../../../shared/validate'
import { Button } from './ui/button'
import { Dialog } from './ui/dialog'

const INPUT = 'w-full rounded border border-line bg-bg px-2 py-1.5 text-fg'

interface FieldProps {
  label: string
  name: string
  defaultValue: string | number
  type?: 'text' | 'number'
  placeholder?: string
  className?: string
}

const Field = ({ label, name, type = 'text', className, ...rest }: FieldProps) => (
  <label className={className}>
    <span className="mb-1 block text-xs text-muted">{label}</span>
    <input name={name} type={type} step="any" className={INPUT} {...rest} />
  </label>
)

interface FormProps {
  /** null: add a new target. */
  target: TargetConfig | null
  onClose: () => void
  onSaved: (targetId: string) => void
}

export const TargetFormDialog = ({ target, onClose, onSaved }: FormProps) => {
  const [kind, setKind] = useState<TargetKind>(target ? target.kind : 'http')
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    const text = (name: string) => String(data.get(name) || '').trim()
    // An empty number field must not silently become 0.
    const number = (name: string) => (text(name) === '' ? Number.NaN : Number(text(name)))
    const parsed = parseTargetInput({
      name: text('name'),
      kind,
      url: text('url'),
      host: text('host'),
      port: kind === 'tcp' ? number('port') : 0,
      intervalS: number('intervalS'),
      timeoutS: number('timeoutS'),
      degradedMs: number('degradedMs'),
      failureThreshold: number('failureThreshold')
    })
    if (!parsed.ok) {
      setError(parsed.error)
      return
    }
    setSaving(true)
    if (target) {
      const result = await window.pulseops.updateTarget(target.id, parsed.value)
      setSaving(false)
      if (result.ok) {
        onSaved(target.id)
      } else {
        setError(result.error)
      }
    } else {
      const result = await window.pulseops.addTarget(parsed.value)
      setSaving(false)
      if (result.ok) {
        onSaved(result.value)
      } else {
        setError(result.error)
      }
    }
  }

  return (
    <Dialog title={target ? '대상 수정' : '대상 추가'} onClose={onClose}>
      <form onSubmit={(event) => void submit(event)} noValidate className="grid grid-cols-2 gap-3">
        <Field
          label="이름"
          name="name"
          defaultValue={target ? target.name : ''}
          className="col-span-2"
        />
        <div className="col-span-2">
          <label htmlFor="target-kind" className="mb-1 block text-xs text-muted">
            유형
          </label>
          <select
            id="target-kind"
            name="kind"
            value={kind}
            onChange={(event) => setKind(event.target.value as TargetKind)}
            className={INPUT}
          >
            <option value="http">HTTP / HTTPS</option>
            <option value="tcp">TCP 포트</option>
          </select>
        </div>
        {kind === 'http' ? (
          <Field
            label="URL"
            name="url"
            defaultValue={target ? target.url : ''}
            placeholder="http://127.0.0.1:8000/health"
            className="col-span-2"
          />
        ) : (
          <>
            <Field label="호스트" name="host" defaultValue={target ? target.host : ''} />
            <Field
              label="포트"
              name="port"
              type="number"
              defaultValue={target && target.port ? target.port : ''}
            />
          </>
        )}
        <Field
          label="점검 주기 (초)"
          name="intervalS"
          type="number"
          defaultValue={target ? target.intervalS : 5}
        />
        <Field
          label="타임아웃 (초)"
          name="timeoutS"
          type="number"
          defaultValue={target ? target.timeoutS : 3}
        />
        <Field
          label="지연 기준 (ms)"
          name="degradedMs"
          type="number"
          defaultValue={target ? target.degradedMs : 1000}
        />
        <Field
          label="장애 판정 연속 실패 횟수"
          name="failureThreshold"
          type="number"
          defaultValue={target ? target.failureThreshold : 3}
        />
        <p role="alert" className="col-span-2 min-h-5 text-down">
          {error}
        </p>
        <div className="col-span-2 flex justify-end gap-2">
          <Button onClick={onClose}>취소</Button>
          <Button type="submit" variant="primary" disabled={saving}>
            저장
          </Button>
        </div>
      </form>
    </Dialog>
  )
}

interface RemoveProps {
  target: TargetConfig
  onClose: () => void
}

export const RemoveDialog = ({ target, onClose }: RemoveProps) => {
  const [error, setError] = useState('')

  const remove = async () => {
    const result = await window.pulseops.removeTarget(target.id)
    if (result.ok) {
      onClose()
    } else {
      setError(result.error)
    }
  }

  return (
    <Dialog title="대상 삭제" onClose={onClose}>
      <p>
        “{target.name}”의 감시를 중단하고 삭제합니다. 장애 이력은 남습니다. 되돌릴 수 없습니다.
      </p>
      <p role="alert" className="min-h-5 text-down">
        {error}
      </p>
      <div className="flex justify-end gap-2">
        <Button onClick={onClose}>취소</Button>
        <Button variant="danger" onClick={() => void remove()}>
          삭제
        </Button>
      </div>
    </Dialog>
  )
}

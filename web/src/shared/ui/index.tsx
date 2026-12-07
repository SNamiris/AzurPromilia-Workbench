import { useEffect, useId, useRef, useState } from 'react'
import type { ButtonHTMLAttributes, CSSProperties, ReactNode } from 'react'
import { Check, ChevronDown, Search, X } from 'lucide-react'

export function Button({ variant = '', className = '', ...props }: ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: 'primary' | 'danger' | 'quiet' | '';
}) {
  return <button type="button" {...props} className={`button ${variant} ${className}`}/>
}

export function Badge({ children, color, className = '' }: { children: ReactNode; color?: string; className?: string }) {
  return <span className={`badge ${className}`} style={accentStyle(color)}>{children}</span>
}

export const accentStyle = (color?: string): CSSProperties | undefined =>
  color ? { '--accent': color } as CSSProperties : undefined

export function Card({ title, icon, action, children, className = '', id }: {
  title: string; icon?: ReactNode; action?: ReactNode; children: ReactNode; className?: string; id?: string;
}) {
  return <section className={`card ${className}`} id={id}>
    <header className="card-header"><h2>{icon}{title}</h2>{action}</header>
    <div className="card-body">{children}</div>
  </section>
}

export function Switch({ label, checked, onChange, disabled }: {
  label: string; checked: boolean; onChange: (checked: boolean) => void; disabled?: boolean;
}) {
  return <button type="button" className="switch-control" role="switch" aria-checked={checked}
    onClick={() => onChange(!checked)} disabled={disabled}>
    <span className="switch-track" aria-hidden="true"/><span>{label}</span>
  </button>
}

export function Tabs<T extends string>({ options, value, onChange, label, disabled }: {
  options: { value: T; label: string }[]; value: T; onChange: (value: T) => void; label: string; disabled?: boolean;
}) {
  return <div className="segmented" role="group" aria-label={label}>
    {options.map(option => <button type="button" key={option.value} aria-pressed={value === option.value}
      disabled={disabled} onClick={() => onChange(option.value)}>{option.label}</button>)}
  </div>
}

export function NumberField({ label, value, min, max, onChange, disabled, step = 1, suffix, className = '' }: {
  label: string; value: number; min: number; max: number; onChange: (value: number) => void;
  disabled?: boolean; step?: number; suffix?: string; className?: string;
}) {
  const [draft, setDraft] = useState<string | null>(null)
  function update(raw: string) {
    setDraft(raw)
    const next = Number(raw)
    if (raw !== '' && Number.isFinite(next) && next >= min && next <= max && (step !== 1 || Number.isInteger(next))) {
      onChange(next)
    }
  }
  return <label className={`field ${className}`}>
    <span>{label}</span>
    <span className="number-input"><input type="number" min={min} max={max} step={step} value={draft ?? value}
      onChange={event => update(event.target.value)} disabled={disabled}
      onBlur={() => {
        if (draft !== null && draft !== '' && Number.isFinite(Number(draft))) {
          const next = step === 1 ? Math.trunc(Number(draft)) : Number(draft)
          const bounded = Math.max(min, Math.min(max, next))
          if (bounded !== value) onChange(bounded)
        }
        setDraft(null)
      }}
      onKeyDown={event => { if (event.key === 'Enter') event.currentTarget.blur() }}/>
    {suffix && <span aria-hidden="true">{suffix}</span>}</span>
  </label>
}

export function SelectField({ label, value, onChange, options, disabled }: {
  label: string; value: string | number; onChange: (value: string) => void;
  options: { value: string | number; label: string }[]; disabled?: boolean;
}) {
  return <label className="field"><span>{label}</span>
    <select value={value} onChange={event => onChange(event.target.value)} disabled={disabled}>
      {options.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}
    </select>
  </label>
}

export function Modal({ open, title, onClose, children, drawer = false, className = '' }: {
  open: boolean; title: string; onClose: () => void; children: ReactNode; drawer?: boolean; className?: string;
}) {
  const ref = useRef<HTMLDialogElement>(null)
  const titleId = useId()
  useEffect(() => {
    const dialog = ref.current
    if (open && !dialog?.open) dialog?.showModal()
    if (!open && dialog?.open) dialog.close()
  }, [open])
  return <dialog ref={ref} className={`modal ${drawer ? 'drawer' : ''} ${className}`} aria-labelledby={titleId}
    onCancel={event => { event.preventDefault(); onClose() }}>
    {open && <div className="modal-frame">
      <header className="modal-header">
        <h2 id={titleId}>{title}</h2>
        <Button className="icon-button" variant="quiet" onClick={onClose} aria-label="关闭"><X size={19}/></Button>
      </header>
      <div className="modal-body">{children}</div>
    </div>}
  </dialog>
}

export interface SelectOption {
  id: number; label: string; meta?: string; description?: string; keywords?: string;
  color?: string; disabled?: string; group?: string; rainbow?: boolean;
}

export function SearchSelect({ label, selected, options, onSelect, filters, placeholder = '点击选择' }: {
  label: string; selected?: SelectOption; options: SelectOption[]; onSelect: (id: number) => void;
  filters?: ReactNode; placeholder?: string;
}) {
  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState('')
  const terms = query.toLocaleLowerCase().split(/\s+/).filter(Boolean)
  const visible = options.filter(option => {
    const text = [option.label, option.meta, option.description, option.keywords, option.id].join(' ').toLocaleLowerCase()
    return terms.every(term => text.includes(term))
  })
  const groups = [...new Set(visible.map(option => option.group || ''))]

  function pick(option: SelectOption) {
    if (option.disabled) return
    onSelect(option.id)
    setOpen(false)
  }

  return <>
    <button type="button" className={`select-trigger ${selected?.rainbow ? 'rainbow' : ''}`}
      style={accentStyle(selected?.color)} aria-label={selected ? `${label}，当前 ${selected.label}` : label}
      aria-haspopup="dialog" onClick={() => { setQuery(''); setOpen(true) }}>
      <span className="select-text"><strong>{selected?.label ?? placeholder}</strong>
        {selected?.meta && <small>{selected.meta}</small>}</span><ChevronDown size={16}/>
    </button>
    <Modal open={open} title={label} onClose={() => setOpen(false)}>
      <form onSubmit={event => {
        event.preventDefault()
        const candidate = visible.find(option => !option.disabled)
        if (candidate) pick(candidate)
      }} className="search-field">
        <Search size={17}/><input aria-label="搜索" autoFocus placeholder="搜索名称、效果、属性或 ID" value={query}
          onChange={event => setQuery(event.target.value)}/>
      </form>
      {filters && <div className="selector-filters">{filters}</div>}
      <div className="selector-count">{visible.length} 个选项</div>
      <div className="selector-list">
        {groups.map(group => <div key={group}>
          {group && <h3 className="selector-group">{group}</h3>}
          {visible.filter(option => (option.group || '') === group).map(option => <button key={option.id}
            type="button" disabled={!!option.disabled} className={`option ${option.rainbow ? 'rainbow' : ''}`}
            style={accentStyle(option.color)} onClick={() => pick(option)}>
            <span><strong>{option.label}</strong>{option.meta && <small>{option.meta}</small>}
              {option.description && <small className="option-desc">{option.description}</small>}</span>
            {option.disabled ? <span className="option-lock">{option.disabled}</span> :
              selected?.id === option.id && <Check size={17} aria-label="已选择"/>}
          </button>)}
        </div>)}
        {visible.length === 0 && <p className="empty">没有匹配项，试试其他关键字或筛选条件。</p>}
      </div>
    </Modal>
  </>
}

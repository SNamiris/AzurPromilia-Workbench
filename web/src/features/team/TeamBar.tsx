import { ArrowLeft, ArrowRight, Boxes, ChevronRight, FolderOpen, Plus, ShieldAlert, X, type LucideIcon } from 'lucide-react'
import type { MouseEvent } from 'react'
import { useEffect, useRef } from 'react'
import { findHero, named, uniqueConflictItems } from './defaults'
import { ELEMENT_COLORS } from '../../shared/combat/theme'
import { useTeam } from './teamStore'
import { accentStyle, Badge, Button, Switch } from '../../shared/ui'
import type { PagePath } from '../../app/routes'

export function TeamBar({ pages, path, navigate, openPresets }: {
  pages: ReadonlyArray<{ path: PagePath; name: string; icon: LucideIcon }>
  path: PagePath
  navigate: (event: MouseEvent<HTMLAnchorElement>, path: PagePath) => void
  openPresets: () => void
}) {
  const team = useTeam()
  const header = useRef<HTMLElement>(null)
  useEffect(() => {
    const element = header.current
    if (!element) return
    const observer = new ResizeObserver(() =>
      document.documentElement.style.setProperty('--header-height', `${element.offsetHeight}px`))
    observer.observe(element)
    return () => observer.disconnect()
  }, [])
  const { config, catalog, active, snapshot, busy, stale, error, compare } = team
  if (!config || !catalog) return null
  const conflicts = uniqueConflictItems(snapshot)
  const mixedFactors = config.enable_factors == null && config.slots.some(slot => slot.kibo?.enable_factors === false)
  const bonuses = snapshot?.global_summary
  const bonusCount = bonuses ? bonuses.totems.length + bonuses.abyss_buff_ids.length + bonuses.custom_count
    + Object.values(bonuses.kibo_iconography).filter(pet => Object.keys(pet.total).length > 0).length : 0
  const globalState = !config.global_bonuses.enabled ? '已暂停' : stale ? '待同步' : `${bonusCount} 项生效`
  return <header className="workspace-header" ref={header}>
    <div className="shell">
      <div className="masthead">
        <div className="brand"><span className="brand-symbol"><Boxes size={22}/></span>
          <div><strong>星原战斗工坊</strong><small>蓝色星原：旅谣</small></div>
        </div>
        <nav className="main-nav" style={{ gridTemplateColumns: `repeat(${pages.length}, minmax(0, 1fr))` }} aria-label="工作台页面">
          {pages.map(({ path: target, name, icon: Icon }) => <a href={target} key={target}
            onClick={event => navigate(event, target)} aria-current={path === target ? 'page' : undefined}>
            <Icon size={17}/>{name}</a>)}
        </nav>
        <div className="header-tools">
          <a className="global-status-link" href="/global" onClick={event => navigate(event, '/global')}>
            <Badge color={config.global_bonuses.enabled ? 'var(--blue)' : 'var(--warn)'}>全局 {globalState}</Badge>
          </a>
          <Button onClick={openPresets}><FolderOpen size={17}/><span>预设方案</span></Button>
        </div>
      </div>
      <div className="team-line">
        <div className="team-slots" aria-label="编队槽位">
          {[0, 1, 2].map(index => {
            const slot = config.slots[index]
            if (!slot) {
              return <button type="button" className="empty-slot" key={index} onClick={team.addSlot}
                disabled={index !== config.slots.length} aria-label={`添加 ${index + 1} 号位`}>
                <span className="slot-index">0{index + 1}</span><Plus size={15}/><span>添加角色</span>
              </button>
            }
            const hero = findHero(catalog, slot.hero.hero_id)
            const kibo = named(catalog.kibos, slot.kibo?.pet_id)
            const color = ELEMENT_COLORS[hero?.elements[0] ?? 0]
            return <div key={index} className={`team-slot ${active === index ? 'active-slot' : ''}`} style={accentStyle(color)}>
              <button type="button" className="slot-select" aria-pressed={active === index} onClick={() => team.setActive(index)}>
                <span className="slot-index">0{index + 1}</span>
                <span className="slot-copy"><strong>{hero?.name ?? slot.hero.hero_id}</strong>
                  <small>{kibo ? `${kibo.name} · 牵绊 Lv ${slot.kibo?.favorability}${slot.kibo?.in_party ? '' : ' · 离线'}` : '无伴战奇波'}</small></span>
                {hero && <small className="slot-profession">{catalog.professions[hero.profession_id]?.name}</small>}
              </button>
              {config.slots.length > 1 && <div className="slot-actions">
                <button type="button" onClick={() => team.moveSlot(index, -1)} disabled={index === 0} aria-label={`左移 ${index + 1} 号位`}><ArrowLeft size={13}/></button>
                <button type="button" onClick={() => team.moveSlot(index, 1)} disabled={index === config.slots.length - 1} aria-label={`右移 ${index + 1} 号位`}><ArrowRight size={13}/></button>
                <button type="button" onClick={() => team.removeSlot(index)} aria-label={`移除 ${index + 1} 号位`}><X size={14}/></button>
              </div>}
            </div>
          })}
        </div>
        <div className="global-controls">
          <Switch label="启用因子" checked={config.enable_factors ?? !mixedFactors} onChange={team.setFactors}/>
          <Switch label="因子对照" checked={compare} onChange={team.setCompare}/>
        </div>
      </div>
      {(error || conflicts.length > 0) && <div className="header-alert" role={error ? 'alert' : 'status'}>
        <ShieldAlert size={16}/>
        {error ? <span>{error}{snapshot && ' · 下方保留最近一次有效面板'}</span> :
          <span>同源唯一效果{stale ? '（上一面板）' : '（共享上限与计时）'}：{conflicts.map(item => `${item.name}（${item.slots.join('、')} 号位）`).join(' / ')}</span>}
      </div>}
    </div>
    <div className="workspace-status">
      <div className="shell status-content"><span>编队 <strong>{config.slots.length} / 3</strong></span>
        <ChevronRight size={12}/><span>当前 <strong>{active + 1} 号位</strong></span>
        <span className="global-status-text">全局增益 <strong>{globalState}</strong></span>
        <Badge color={error ? 'var(--danger)' : busy ? 'var(--warn)' : 'var(--success)'}>
          <span className={`status-dot ${busy ? 'pulse' : ''}`}/>
          <span role="status">{error ? '配置待修正' : busy ? '面板计算中' : '面板已同步'}</span>
        </Badge>
      </div>
    </div>
  </header>
}

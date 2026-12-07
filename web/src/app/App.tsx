import { Activity, ChevronRight, Radar } from 'lucide-react'
import { useEffect, useState } from 'react'
import type { MouseEvent } from 'react'
import { TeamBar } from '../features/team/TeamBar'
import { PresetDrawer } from '../features/presets/PresetDrawer'
import { Badge, Button } from '../shared/ui'
import { findHero, named } from '../features/team/defaults'
import { useTeam } from '../features/team/teamStore'
import { HeroPage } from '../features/hero/HeroPage'
import { KiboPage } from '../features/kibo/KiboPage'
import { GlobalPage } from '../features/globals/GlobalPage'
import { RotationPage } from '../features/rotation/RotationPage'
import { currentPath, PAGES, type PagePath } from './routes'

export function App() {
  const team = useTeam()
  const [path, setPath] = useState(currentPath)
  const [openedRotation, setOpenedRotation] = useState(path === '/rotation')
  useEffect(() => {
    function onPop() {
      const next = currentPath()
      setPath(next)
      if (next === '/rotation') setOpenedRotation(true)
    }
    window.addEventListener('popstate', onPop)
    return () => window.removeEventListener('popstate', onPop)
  }, [])
  function navigate(event: MouseEvent<HTMLAnchorElement>, next: PagePath) {
    if (event.button !== 0 || event.metaKey || event.ctrlKey || event.altKey || event.shiftKey) return
    event.preventDefault()
    if (path === next) return
    window.history.pushState(null, '', next)
    setPath(next)
    if (next === '/rotation') setOpenedRotation(true)
    window.scrollTo(0, 0)
  }
  if (!team.catalog || !team.config) return <main className="startup">
    <div className="brand-symbol"><Radar size={27}/></div><h1>星原战斗工坊</h1>
    <p className={team.bootError ? 'notice error' : 'muted'} role={team.bootError ? 'alert' : 'status'}>
      {team.bootError || '正在读取战斗数据与编队预设…'}
    </p>
    {team.bootError && <Button variant="primary" onClick={team.retry}>重新连接</Button>}
  </main>

  const slot = team.config.slots[team.active]
  const hero = findHero(team.catalog, slot.hero.hero_id)
  const kibo = named(team.catalog.kibos, slot.kibo?.pet_id)
  const page = PAGES.find(page => page.path === path) ?? PAGES[0]
  return <>
    <a href="#main" className="skip-link">跳到配置区</a>
    <TeamBar pages={PAGES} path={path} navigate={navigate} openPresets={() => team.openPresets()}/>
    <main className="shell workspace" id="main">
      <div className="page-heading">
        <div>
          <div className="page-context"><Activity size={15}/><span>战斗与配装</span><ChevronRight size={13}/>
            <span>{path === '/rotation' ? '编队预演' : path === '/global' ? '全队配置' : `${team.active + 1} 号位`}</span></div>
          <h1>{page.name}</h1>
          <p>{path === '/' ? '调整角色养成、灵子与装备，实时查看局外面板。' :
            path === '/kibo' ? '配置伴战物种、潜能与八槽因子，查看双向牵绊。' :
              path === '/global' ? '管理家园图腾、图鉴调查、深渊词条与自定义属性。' : '设置敌方与模拟规则，规划合击插点，结算整轴伤害并对比奇波因子。'}</p>
        </div>
        {(path === '/' || path === '/kibo') && <div className="page-subject">
          {hero && <Badge color={team.catalog.elements[hero.elements[0]]?.color}>{hero.name}</Badge>}
          {kibo && <Badge color={team.catalog.elements[kibo.elements[0]]?.color}>{kibo.name}</Badge>}
        </div>}
      </div>
      {path === '/' && <HeroPage/>}
      {path === '/kibo' && <KiboPage/>}
      {path === '/global' && <GlobalPage/>}
      {openedRotation && <div hidden={path !== '/rotation'}><RotationPage/></div>}
    </main>
    <PresetDrawer/>
  </>
}

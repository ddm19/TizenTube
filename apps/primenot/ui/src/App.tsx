import { useCallback, useEffect, useState } from 'react';
import type { Card } from './lib/api';
import { loadStack, play, saveStack, type Screen } from './lib/nav';
import { Home } from './screens/Home';
import { Detail } from './screens/Detail';
import { Search } from './screens/Search';
import s from './App.module.scss';

const keyOf = (sc: Screen, i: number) => `${i}:${sc.name}:${sc.name === 'home' ? sc.path : sc.name === 'detail' ? sc.link : ''}`;

export function App() {
  const [stack, setStack] = useState<Screen[]>(loadStack);

  useEffect(() => saveStack(stack), [stack]);

  const push = useCallback((sc: Screen) => setStack((st) => [...st, sc]), []);
  const back = useCallback(() => setStack((st) => (st.length > 1 ? st.slice(0, -1) : (window.close(), st))), []);
  const replaceTop = useCallback((sc: Screen) => setStack((st) => [...st.slice(0, -1), sc]), []);
  const onPlay = useCallback((url: string) => play(url, stack), [stack]);
  const onOpen = useCallback((c: Card) => push({ name: 'detail', link: c.link }), [push]);
  const onNav = useCallback((path: string) => (path === 'search' ? push({ name: 'search', phrase: '' }) : setStack([{ name: 'home', path }])), [push]);
  const onPhrase = useCallback((phrase: string) => replaceTop({ name: 'search', phrase }), [replaceTop]);
  const onSeason = useCallback((link: string) => replaceTop({ name: 'detail', link }), [replaceTop]);

  return (
    <div className={s.root}>
      {stack.map((sc, i) => {
        const active = i === stack.length - 1;
        return (
          <div key={keyOf(sc, i)} className={active ? s.layer : s.hidden}>
            {sc.name === 'home' && <Home path={sc.path} active={active} onNav={onNav} onOpen={onOpen} onPlay={onPlay} onBack={back} />}
            {sc.name === 'detail' && <Detail link={sc.link} active={active} onPlay={onPlay} onBack={back} onSeason={onSeason} />}
            {sc.name === 'search' && <Search phrase={sc.phrase} active={active} onPhrase={onPhrase} onOpen={onOpen} onPlay={onPlay} onBack={back} />}
          </div>
        );
      })}
    </div>
  );
}

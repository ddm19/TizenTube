import { useCallback, useEffect, useState } from 'react';
import { activeProfile, type Card } from './lib/api';
import { loadStack, play, saveStack, type Screen } from './lib/nav';
import { Home } from './screens/Home';
import { Detail } from './screens/Detail';
import { Search } from './screens/Search';
import s from './App.module.scss';

export function App() {
  const [stack, setStack] = useState<Screen[]>(loadStack);
  const [profile, setProfile] = useState('');
  const top = stack[stack.length - 1];

  useEffect(() => saveStack(stack), [stack]);
  useEffect(() => {
    const t = setInterval(() => {
      const p = activeProfile();
      if (p) {
        setProfile(p);
        clearInterval(t);
      }
    }, 500);
    return () => clearInterval(t);
  }, []);

  const push = useCallback((sc: Screen) => setStack((st) => [...st, sc]), []);
  const back = useCallback(() => setStack((st) => (st.length > 1 ? st.slice(0, -1) : (window.close(), st))), []);
  const replaceTop = useCallback((sc: Screen) => setStack((st) => [...st.slice(0, -1), sc]), []);
  const onPlay = useCallback((url: string) => play(url, stack), [stack]);
  const onOpen = useCallback((c: Card) => push({ name: 'detail', link: c.link }), [push]);
  const onNav = useCallback((path: string) => (path === 'search' ? push({ name: 'search', phrase: '' }) : setStack([{ name: 'home', path }])), [push]);
  const onPhrase = useCallback((phrase: string) => replaceTop({ name: 'search', phrase }), [replaceTop]);

  return (
    <div className={s.root}>
      {top.name === 'home' && <Home key={top.path} path={top.path} profile={profile} active onNav={onNav} onOpen={onOpen} onPlay={onPlay} onBack={back} />}
      {top.name === 'detail' && <Detail key={top.link} link={top.link} active onPlay={onPlay} onBack={back} onSeason={(link) => replaceTop({ name: 'detail', link })} />}
      {top.name === 'search' && <Search phrase={top.phrase} active onPhrase={onPhrase} onOpen={onOpen} onPlay={onPlay} onBack={back} />}
    </div>
  );
}

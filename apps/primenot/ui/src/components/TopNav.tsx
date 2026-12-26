import { memo } from 'react';
import { Logo } from './Logo';
import s from './TopNav.module.scss';

export const NAV_ITEMS = [
  { label: 'Buscar', path: 'search' },
  { label: 'Inicio', path: '/' },
  { label: 'Películas', path: '/movie' },
  { label: 'Series', path: '/tv' },
];

interface Props {
  current: string;
  focus: number;
  profile: string;
}

export const TopNav = memo(function TopNav({ current, focus, profile }: Props) {
  return (
    <div className={s.bar}>
      <Logo />
      <div className={s.items}>
        {NAV_ITEMS.map((it, i) => (
          <div key={it.path} className={[s.item, it.path === current && s.current, i === focus && s.focused].filter(Boolean).join(' ')}>
            {it.label}
          </div>
        ))}
      </div>
      {profile && (
        <div className={s.profile}>
          <div className={s.avatar}>{profile[0]}</div>
          {profile}
        </div>
      )}
    </div>
  );
});

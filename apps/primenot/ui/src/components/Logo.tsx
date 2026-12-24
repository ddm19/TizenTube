import s from './Logo.module.scss';

export function Logo() {
  return (
    <span className={s.logo}>
      primen<span className={s.tick}>&rsquo;</span>t
    </span>
  );
}

import type { Card } from '../lib/api';
import s from './CardRow.module.scss';

interface Props {
  row: { title: string; cards: Card[] };
  focus: number | null;
}

const STEP = 424;

export function CardRow({ row, focus }: Props) {
  const shift = focus === null ? 0 : Math.max(0, focus - 1) * STEP;
  return (
    <div className={[s.row, focus === null && s.dim].filter(Boolean).join(' ')}>
      {row.title && <div className={s.title}>{row.title}</div>}
      <div className={s.track} style={{ transform: `translateX(${-shift}px)` }}>
        {row.cards.map((c, i) => (
          <div key={c.id + i} className={[s.card, focus === i && s.focused].filter(Boolean).join(' ')}>
            {c.image ? <img src={c.image} alt="" loading="lazy" /> : null}
            {(!c.image || focus === i) && <div className={s.label}>{c.title}</div>}
            {c.progress > 0 && <div className={s.progress} style={{ width: `${Math.min(100, c.progress)}%` }} />}
          </div>
        ))}
      </div>
    </div>
  );
}

import { memo, useRef } from 'react';
import type { Card } from '../lib/api';
import { sized, fallbackTo } from '../lib/image';
import s from './CardRow.module.scss';

interface Props {
  row: { title: string; cards: Card[] };
  focus: number | null;
  near?: boolean;
  past?: boolean;
}

const STEP = 424;
const AHEAD = 6;

const Item = memo(function Item({ card: c, focused, left }: { card: Card; focused: boolean; left: number }) {
  return (
    <div className={[s.card, focused && s.focused, !c.image && s.blank].filter(Boolean).join(' ')} style={{ left }}>
      {c.image ? <img src={sized(c.image, 480)} onError={fallbackTo(c.image)} alt="" decoding="async" /> : null}
      {(!c.image || focused) && <div className={s.label}>{c.title}</div>}
      {c.progress > 0 && <div className={s.progress} style={{ width: `${Math.min(100, c.progress)}%` }} />}
    </div>
  );
});

export const CardRow = memo(function CardRow({ row, focus, near = true, past = false }: Props) {
  const reach = useRef(AHEAD);
  reach.current = Math.max(reach.current, (focus ?? 0) + AHEAD);
  const shift = focus === null ? 0 : Math.max(0, focus - 1) * STEP;
  return (
    <div className={[s.row, focus === null && s.dim, past && s.past].filter(Boolean).join(' ')}>
      {row.title && <div className={s.title}>{row.title}</div>}
      <div className={s.track} style={{ transform: `translateX(${-shift}px)` }}>
        {near && row.cards.slice(0, reach.current).map((c, i) => <Item key={c.id + i} card={c} focused={focus === i} left={i * STEP} />)}
      </div>
    </div>
  );
});

import { memo, useEffect, useState } from 'react';
import { sized } from '../lib/image';

interface Props {
  image: string;
  className: string;
}

const WIDTH = 1500;
const SETTLE = 120;

export const Backdrop = memo(function Backdrop({ image, className }: Props) {
  const [shown, setShown] = useState('');

  useEffect(() => {
    if (!image) return setShown('');
    let alive = true;
    const show = (src: string) => {
      const img = new Image();
      img.src = src;
      return img.decode().then(() => alive && setShown(src));
    };
    const t = setTimeout(() => show(sized(image, WIDTH)).catch(() => alive && show(image).catch(() => undefined)), SETTLE);
    return () => {
      alive = false;
      clearTimeout(t);
    };
  }, [image]);

  return <div className={className}>{shown && <img src={shown} alt="" decoding="async" />}</div>;
});

export function sized(url: string, width: number): string {
  if (!/^https:\/\/[^/]*(media-amazon|images-amazon)\.com\//.test(url)) return url;
  if (/_\.\w+$/.test(url)) return url.replace(/_\.(\w+)$/, `_SX${width}_.$1`);
  return url.replace(/\.(jpe?g|png|webp)$/i, `._SX${width}_.$1`);
}

export function fallbackTo(original: string) {
  return (e: { currentTarget: HTMLImageElement }) => {
    if (e.currentTarget.src !== original) e.currentTarget.src = original;
  };
}

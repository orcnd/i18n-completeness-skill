'use client';
import {useTranslations} from 'next-intl';

type Item = {id: string; name: string};

export function Cart({user, items}: {user: {name: string}; items: Item[]}) {
  const t = useTranslations('cart');
  if (items.length === 0) return <p>{t('empty')}</p>;
  return (
    <div>
      <h2>{t('greeting', {name: user.name})}</h2>
      <p>{t('items', {count: items.length})}</p>
      {items.map((item) => (
        <button key={item.id} title={t.rich('remove', {product: item.name, b: (c) => <b>{c}</b>}) as string}>x</button>
      ))}
      <a href="/checkout">{t('checkout')}</a>
    </div>
  );
}
